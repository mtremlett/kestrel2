"""power - SET POWER (O335): the ladder's power curve, read on real prices at a retail size.

A CONTROL is the Turtles' breakout (`RULE`, long-only, the desk's one size and costs) on real lines
whose moves are shuffled within each year by a seed, with an edge PLANTED in the prices: on the day
each trade the rule makes there is filled, the close is pushed up after the open, so the rule is
paid it. No code here reads ahead, so nothing can leak into the desk (premortem 1). The push is
found by bisection until the pooled basket's after-cost Sharpe, rungs off, lies within `WITHIN` of
its target, or the control is refused (premortem 2). A DELAYED copy lands its pushes `lag` sessions
earlier, paid only where the rule already holds; NOISE plants none. Each seed is judged through the
whole ladder as set EPON runs it; each record line is a control's share of seeds gone forward and
what held the rest back, against its bar pre-registered in `docs/DECISIONS.md` (6 Dec).
"""

from __future__ import annotations

import json
import math
import random
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from functools import partial
from itertools import groupby, pairwise
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from desk.lines import Line
from desk.store import Bar
from lab import basket, cell, ladder, ladder_parts, market, members, verdict
from lab.batch import Bars
from lab.cell import Cell
from lab.folds import gaps
from lab.ladder import END, FOLDER, Plan
from lab.ladder_preflight import holed, inputs
from lab.ladder_set_epon import epon, pooled, store
from lab.ladder_survivors import survivors
from lab.rung import Rates

RULE = "breakout_20_10"  #: the control's rule, long-only
TAG, RECORD = "POWER", "POWER.jsonl"
CURVE = Plan(TAG, "set POWER: does the ladder pass a planted edge, and refuse noise?", TAG)
WENT = ("INCUBATE", "PASS")  #: a basket that goes forward
WITHIN = 0.10  #: how far the realised Sharpe may lie from its target, a part of it
SESSIONS = 252  #: a year's sessions, to read a daily Sharpe as a yearly one
FIRST_PUSH, MOST_PUSH, STEPS = 0.001, 0.25, 20  #: the bisection's start, its cap, its steps
CALIBRATION_SEED, NOISE_SEEDS_FROM = 0, 1000  #: never a judged seed: no seed chose its own push
LINES_LEAST, YEARS_LEAST, VENUE = 40, 15, "US"  #: a retail history: US lines at IBKR's fixed plan
BESIDE = market.line_for(ladder.MARKETS[VENUE])  #: the market's line

Make = Callable[[], Bars]
Go = Callable[[Make], Callable[..., str]]


class Refused(ValueError):
    """A control whose push cannot be found within `WITHIN` of its target, or a world too small."""


@dataclass(frozen=True)
class Control:
    """A control: its edge's Sharpe (None, noise), lag, seeds and bar ('least' or 'most' to go)."""

    name: str
    target: float | None
    lag: int = 0
    seeds: int = 20
    bar: tuple[str, float] | None = None

    def seeded(self) -> range:
        """The seeds it is judged on, apart from the calibration's and from noise's own."""
        first = NOISE_SEEDS_FROM if self.target is None else CALIBRATION_SEED + 1
        return range(first, first + self.seeds)


#: The pre-registered controls and RETAIL BARS (chat 506, `docs/DECISIONS.md` 6 Dec).
DELAYED = 1.2  #: the edge whose delayed copies are judged, after its own row
CONTROLS = (
    Control("edge", 0.5),
    Control("edge", 0.8, bar=("least", 0.5)),
    Control("edge", 1.2, bar=("least", 0.8)),
    Control("edge", 1.8),
    *(Control("delayed", DELAYED, lag) for lag in (1, 5, 20)),
    Control("noise", None, seeds=100, bar=("most", 0.05)),
)


@dataclass(frozen=True)
class World:
    """The real lines a control plants in, the pound per dollar and a maker of the real door."""

    lines: tuple[Line, ...]
    pounds: Rates
    real: Make


def moves(bars: Sequence[Bar], seed: int) -> list[float]:
    """Each day's close over the close before, shuffled within its year by the seed: each year's
    moves, so its spread and its whole return, kept; their order gone."""
    rng, out = random.Random(seed), list[float]()  # noqa: S311 - a repeatable control, no secret
    ratios = [(b.day.year, float(b.close / a.close)) for a, b in pairwise(bars)]
    for _, year in groupby(ratios, key=lambda one: one[0]):
        chunk = [ratio for _, ratio in year]
        rng.shuffle(chunk)
        out += chunk
    return out


def _priced(bars: Sequence[Bar], ratios: Sequence[float], push: float, on: set[int]) -> list[Bar]:
    """The bars on the closes the ratios make, each close of a session in `on` pushed up by `push`
    after its open; each bar's own range and volume kept around its new close."""
    out, close = [], float(bars[0].close)
    for t, bar in enumerate(bars):
        lift = 1 + push * (t in on)
        close *= ratios[t - 1] * lift if t else 1
        scale = close / float(bar.close)
        opened = float(bar.open) * scale / lift
        high, low = max(float(bar.high) * scale, opened), min(float(bar.low) * scale, opened)
        o, h, lo, c = (Decimal(f"{x:.4f}") for x in (opened, high, low, close))
        out.append(Bar(bar.day, o, h, lo, c, bar.volume))
    return out


def plant(line: Line, bars: Sequence[Bar], seed: int, push: float, lag: int = 0) -> tuple[Bar, ...]:
    """The line's bars on its moves shuffled by the seed, and the push on the day each trade the
    rule makes there is filled, `lag` sessions earlier."""
    ratios = moves(bars, seed)
    base = _priced(bars, ratios, 0, set())
    at = {bar.day: n for n, bar in enumerate(base)}
    trades = cell.run(Cell(RULE, line, base[0].day, base[-1].day), base).trades
    filled = (at[trade.bought] + 1 for trade in trades)  #: bought on the next open
    on = {t - lag for t in filled if lag < t < len(base)}
    return tuple(_priced(bars, ratios, push, on))


def planted(real: Make, lines: Sequence[Line], push: float, lag: int, seed: int) -> Bars:
    """The door to the world's lines planted by `plant`, and every other line real, as read."""
    door = real()
    made = {line: plant(line, door(line), seed, push, lag) for line in lines}
    return lambda line: made[line] if line in made else door(line)


def realised(world: World, door: Bars) -> float:
    """The pooled basket's after-cost annual Sharpe with every rung off: each line's first-rung
    trades, priced at the desk's fills and costs, pooled and set day by day beside its market."""
    cells, _ = survivors([RULE], world.lines, members.RECORDS)
    firsts = []
    for one in cells:
        made, own, _ = ladder._resolve(one, door)
        try:
            firsts.append((verdict.ready(made, own, world.pounds, ()), own))
        except verdict.TooYoung:  #: a member window too short to trade, as the ladder leaves it
            continue
    book = ladder_parts.marked(firsts, world.pounds)
    gains, _ = basket.days(basket.Against(BESIDE, door(BESIDE), world.pounds, book), len(firsts))
    return basket.standing(gains).sharpe * math.sqrt(SESSIONS)


def calibrate(world: World, target: float) -> tuple[float, float]:
    """The push whose realised Sharpe on the calibration seed lies within `WITHIN` of `target`, and
    that Sharpe, by bisection; refused when none is found under `MOST_PUSH` in `STEPS`."""

    def got(push: float) -> float:
        door = planted(world.real, world.lines, push, 0, CALIBRATION_SEED)
        return realised(world, door)

    low, high = 0.0, FIRST_PUSH
    while (at := got(high)) < target:
        if high * 2 > MOST_PUSH:
            raise Refused(f"a push of {high} reads Sharpe {at:.2f}, short of {target}")
        low, high = high, high * 2
    for _ in range(STEPS):
        if abs(at / target - 1) <= WITHIN:
            return high, at
        middle = (low + high) / 2
        if (seen := got(middle)) < target:
            low = middle
        else:
            high, at = middle, seen
    raise Refused(f"no push within {WITHIN:.0%} of Sharpe {target}: {high} reads {at:.2f}")


def judged(world: World, make: Make, go: Go) -> tuple[str, str]:
    """One seed through the whole ladder as set EPON runs it, in a fresh home of its own (its own
    register of trials, never charged another seed's): its basket's answer and what held it back."""
    with TemporaryDirectory() as scratch:
        home, pounds = Path(scratch), world.pounds
        epon(home, make(), pounds, world.lines, rules=[RULE], go=go(make), plan=CURVE)
        said = (home / FOLDER / "sets" / f"{TAG}.json").read_text()  # bounded: one rule's table
        table = json.loads(said)
    row = next(c for c in table["rules"][0]["cells"] if c["cell"][1] == basket.NAME[0])
    return row["answer"], held_back(row)


def held_back(row: dict[str, Any]) -> str:
    """What kept a basket back, by `verdict.basket_answer`'s rule: each hard gate and the stress
    short of PASS, joined; a STOP or FAULT, or with none short the scorecard's, by its answer."""
    if row["answer"] in (*WENT, "STOP", "FAULT"):  #: said only where it would earn INCUBATE
        return "none" if row["answer"] in WENT else row["answer"].lower()
    said = {name: answer for name, (answer, _) in row["rungs"].items()}
    short = [name for name in (*verdict.HARD, "stress") if said.get(name, "PASS") != "PASS"]
    return "+".join(short) or row["answer"].lower()


def curve(world: World, controls: Sequence[Control], go: Go) -> list[dict[str, Any]]:
    """Each control calibrated (one push a target) and judged on its seeds: its record line."""
    found: dict[float, tuple[float, float]] = {}
    rows = []
    for control in controls:
        push, seen = 0.0, None
        if control.target is not None:
            try:  #: a refusal refuses its control, never the set
                push, seen = found.get(control.target) or calibrate(world, control.target)
            except Refused as why:
                named = {"control": control.name, "target": control.target, "bar": control.bar}
                rows.append(named | {"met": None, "refused": str(why)})  #: a bar withheld
                continue
            found[control.target] = (push, seen)
            if control.lag:  #: measured at its own lag, never the calibrated figure
                at = planted(world.real, world.lines, push, control.lag, CALIBRATION_SEED)
                seen = realised(world, at)
        made = partial(planted, world.real, world.lines, push, control.lag)
        answers = [judged(world, partial(made, seed), go) for seed in control.seeded()]
        rows.append(_row(control, push, seen, answers))
    return rows


RECORD_KEYS = "control target realised lag push seeds share bar met held faults".split()


def _row(
    control: Control, push: float, seen: float | None, answers: Sequence[tuple[str, str]]
) -> dict[str, Any]:
    """A control's record line: its share gone forward, its bar met or not, the first rungs."""
    share = sum(answer in WENT for answer, _ in answers) / len(answers)
    stopped = Counter(rung for answer, rung in answers if answer not in WENT)
    faults, met = sum(answer == "FAULT" for answer, _ in answers), None
    if control.bar is not None and not faults:  #: a FAULT is a broken test: the bar is withheld
        side, bar = control.bar
        met = share >= bar if side == "least" else share <= bar
    realised = None if seen is None else round(seen, 3)
    named = (control.name, control.target, realised, control.lag, push, len(answers), share)
    held = dict(stopped.most_common())
    return dict(zip(RECORD_KEYS, (*named, control.bar, met, held, faults), strict=True))


def said(rows: Sequence[dict[str, Any]], record: Path) -> str:
    """A line a control, and the closing `SET` line for his phone: the bars met, those withheld
    (a FAULT or refused), and whether every delayed copy's share fell below the edge's, no tie."""
    out = [
        f"{r['control']} {r['target']}: REFUSED, {r['refused']}"
        if "refused" in r
        else f"{r['control']} {r['target']} lag {r['lag']} (realised {r['realised']}): "
        f"{r['share']:.0%} of {r['seeds']} seeds forward, bar {r['bar'] or 'none'}, "
        f"met {r['met']}, held back by {r['held'] or 'nothing'}, {r['faults']} FAULT"
        for r in rows
    ]
    delayed = [r["share"] for r in rows if r["target"] == DELAYED and "share" in r]  #: lag order
    falls = len(delayed) > 1 and all(late < delayed[0] for late in delayed[1:])
    bars = [r for r in rows if r.get("bar")]
    met, withheld = (sum(r["met"] is one for r in bars) for one in (True, None))
    out += ["0.5 has no bar: a retail history cannot see so small an edge"]
    closing = f"{met} of {len(bars)} retail bars met ({withheld} withheld), delays fall: {falls}"
    return "\n".join([*out, f"SET {TAG}: {closing}, record {record}"])


def world(home: Path) -> World:
    """`LINES_LEAST` of the store's US lines with no hole and `YEARS_LEAST` years as members (the
    market's aside), spread evenly by symbol, never the first letters only; refused when fewer."""
    held = store(home)
    door, known = held.make(), market.named(home)
    chosen: list[Line] = []
    for line in sorted(held.held, key=lambda one: one.symbol):
        if line.venue != VENUE or line == BESIDE:
            continue
        whole = [Cell(RULE, line, ladder.START, END)]
        if not holed(whole, door, known) and not gaps(inputs(whole, door)):
            chosen.append(line)
    traded, _ = survivors([RULE], chosen, members.RECORDS)  #: its member days, as EPON trades it
    years = timedelta(days=round(365.25 * YEARS_LEAST))
    long = [c.line for c in traded if c.end - max(c.start, door(c.line)[0].day) >= years]
    chosen = sorted(set(long), key=lambda one: one.symbol)
    if len(chosen) < LINES_LEAST:
        raise Refused(f"{len(chosen)} US lines of {YEARS_LEAST} years held, under {LINES_LEAST}")
    spread = chosen[:: len(chosen) // LINES_LEAST][:LINES_LEAST]
    return World(tuple(spread), held.pounds, held.make)


def judge(home: Path) -> str:
    """Set POWER on the store's bars, each seed on the pool, its record `ladder/POWER.jsonl`."""
    rows = curve(world(home), CONTROLS, pooled)
    (record := home / FOLDER / RECORD).parent.mkdir(parents=True, exist_ok=True)
    record.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return said(rows, record)
