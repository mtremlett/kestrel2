"""power - SET POWER (O335): the ladder's power curve, read on real prices at a retail size.

A CONTROL is one rule (`RULE`, the Turtles' breakout, long-only, at the desk's one size and costs)
on real lines whose days are shuffled within each year (each year's moves and spread kept, their
order a seed's), with an edge PLANTED in the prices: on the day after each of the shuffled line's
own breakouts its close is pushed up by `push`, after that day's open, so a rule that buys on the
next open is paid it. The rule judged is a real one that reads no bar ahead: no code here sees
tomorrow, so nothing can leak into the desk, whose engine stays future-blind (premortem 1).
The push is never trusted by its size: it is found by bisection on the calibration seed until
the pooled basket's after-cost annual Sharpe, rungs off, lies within `WITHIN` of its target, or the
control is refused (premortem 2). A DELAYED copy lands the same push `lag` days before the rule can
buy it; NOISE plants none. Each control is judged on its seeds through the whole ladder as set EPON
runs it, one fresh home a seed, and each record line says the share of seeds whose basket went
forward (INCUBATE or PASS) and the first rung that stopped the rest, against its bar pre-registered
in `docs/DECISIONS.md` before the first run (6 Dec).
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
from itertools import accumulate, groupby, pairwise
from operator import mul
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from desk.lines import LINES, Line
from desk.store import Bar
from lab import basket, folds, ladder, ladder_preflight, ladder_set_epon, market, members, verdict
from lab.batch import Bars
from lab.cell import Cell
from lab.ladder import END, FOLDER, Plan
from lab.ladder_survivors import survivors
from lab.rung import Rates

RULE, ENTRY = "breakout_20_10", 20  #: the control's rule and its entry's length (`_Breakout`)
TAG, RECORD = "POWER", "POWER.jsonl"
CURVE = Plan(TAG, "set POWER: does the ladder pass a planted edge, and refuse noise?", TAG)
WENT = ("INCUBATE", "PASS")  #: a basket that goes forward
WITHIN = 0.10  #: how far the realised Sharpe may lie from its target, a part of it
SESSIONS = 252  #: a year's sessions, to read a daily Sharpe as a yearly one
FIRST_PUSH, MOST_PUSH, STEPS = 0.0005, 0.05, 20  #: the bisection's start, its cap, its steps
CALIBRATION_SEED, NOISE_SEEDS_FROM = 0, 1000  #: never a judged seed: no seed chose its own push
LINES_LEAST, YEARS_LEAST, VENUE = 40, 15, "US"  #: a retail history: US lines at IBKR's fixed plan

Make = Callable[[], Bars]
Go = Callable[[Make], Callable[..., str]]


class Refused(ValueError):
    """A control whose push cannot be found within `WITHIN` of its target, or a world too small."""


@dataclass(frozen=True)
class Control:
    """A control: its name, the Sharpe its edge is calibrated to (None for noise), its lag, its
    seeds, and its bar: the share of seeds that must go forward ('least') or may ('most')."""

    name: str
    target: float | None
    lag: int = 0
    seeds: int = 20
    bar: tuple[str, float] | None = None

    def seeded(self) -> range:
        """The seeds it is judged on, apart from the calibration's and from noise's own."""
        first = NOISE_SEEDS_FROM if self.target is None else CALIBRATION_SEED + 1
        return range(first, first + self.seeds)


#: The pre-registered controls and RETAIL BARS (chat 506, `docs/DECISIONS.md` 6 Dec): Sharpe 1.2
#: passes at least 80% of seeds, 0.8 at least 50%, 0.5 and 1.8 reported with no bar, the delayed
#: copies of 1.2 reported (their share must fall as the lag grows), noise at most 5% of 100.
CONTROLS = (
    Control("edge", 0.5),
    Control("edge", 0.8, bar=("least", 0.5)),
    Control("edge", 1.2, bar=("least", 0.8)),
    Control("edge", 1.8),
    *(Control("delayed", 1.2, lag) for lag in (1, 5, 20)),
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


def plant(bars: Sequence[Bar], seed: int, push: float, lag: int = 0) -> tuple[Bar, ...]:
    """The line's bars on its moves shuffled by the seed, each close after a breakout of the
    shuffled closes (over the `ENTRY` before it) pushed up by `push` between its open and its close,
    `lag` days before the rule's next open; each bar's own range and volume kept around it."""
    ratios = moves(bars, seed)
    base = list(accumulate(ratios, mul, initial=float(bars[0].close)))
    up = range(ENTRY, len(base))
    pushed = {s + 1 - lag for s in up if base[s] > max(base[s - ENTRY : s])}
    out, close = [], float(bars[0].close)
    for t, bar in enumerate(bars):
        lift = 1 + push * (t in pushed)
        close *= ratios[t - 1] * lift if t else 1
        scale = close / float(bar.close)
        opened = float(bar.open) * scale / lift
        high, low = max(float(bar.high) * scale, opened), min(float(bar.low) * scale, opened)
        o, h, lo, c = (Decimal(f"{x:.4f}") for x in (opened, high, low, close))
        out.append(Bar(bar.day, o, h, lo, c, bar.volume))
    return tuple(out)


def planted(real: Make, lines: Sequence[Line], push: float, lag: int, seed: int) -> Bars:
    """The door to the world's lines planted by `plant`, and every other line real, as read."""
    door = real()
    made = {line: plant(door(line), seed, push, lag) for line in lines}
    return lambda line: made[line] if line in made else door(line)


def _market() -> Line:
    return next(one for one in LINES if one.symbol == ladder.MARKETS[VENUE])


def realised(world: World, door: Bars) -> float:
    """The pooled basket's after-cost annual Sharpe with every rung off: each line's first-rung
    trades, priced at the desk's fills and costs, pooled and set day by day beside its market."""
    cells, _ = survivors([RULE], world.lines, members.RECORDS)
    firsts = []
    for one in cells:
        made, own, _ = ladder._resolve(one, door)
        try:
            firsts.append(verdict.ready(made, own, world.pounds, ()))
        except verdict.TooYoung:  #: a member window too short to trade, as the ladder leaves it
            continue
    against = basket.Against(_market(), door(_market()), world.pounds)
    gains, _ = basket.days(basket.pool(firsts), against)
    return basket.standing(gains).sharpe * math.sqrt(SESSIONS)


def calibrate(world: World, target: float) -> tuple[float, float]:
    """The push whose realised Sharpe on the calibration seed lies within `WITHIN` of `target`, and
    that Sharpe, by bisection; refused when none is found under `MOST_PUSH` in `STEPS`."""

    def got(push: float) -> float:
        door = planted(world.real, world.lines, push, 0, CALIBRATION_SEED)
        return realised(world, door)

    low, high = 0.0, FIRST_PUSH
    while (at := got(high)) < target:
        if high >= MOST_PUSH:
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
    register of trials, never charged another seed's): its basket's answer, and the first rung that
    failed it ('none' when none did)."""
    with TemporaryDirectory() as scratch:
        home, pounds = Path(scratch), world.pounds
        ladder_set_epon.epon(
            home, make(), pounds, world.lines, rules=[RULE], go=go(make), plan=CURVE
        )
        said = (home / FOLDER / "sets" / f"{TAG}.json").read_text()  # bounded: one rule's table
        table = json.loads(said)
    row = next(c for c in table["rules"][0]["cells"] if c["cell"][1] == basket.NAME[0])
    stopped = next((name for name, (said, _) in row["rungs"].items() if said == "FAIL"), "none")
    return row["answer"], stopped


def curve(world: World, controls: Sequence[Control], go: Go) -> list[dict[str, Any]]:
    """Each control calibrated (one push a target) and judged on its seeds: its record line."""
    found: dict[float, tuple[float, float]] = {}
    rows = []
    for control in controls:
        push, seen = 0.0, None
        if control.target is not None:
            push, seen = found.setdefault(control.target, calibrate(world, control.target))
        made = partial(planted, world.real, world.lines, push, control.lag)
        answers = [judged(world, partial(made, seed), go) for seed in control.seeded()]
        rows.append(_row(control, push, seen, answers))
    return rows


def _row(
    control: Control, push: float, seen: float | None, answers: Sequence[tuple[str, str]]
) -> dict[str, Any]:
    """A control's record line: its share gone forward, its bar met or not, the first rungs."""
    share = sum(answer in WENT for answer, _ in answers) / len(answers)
    stopped = Counter(rung for answer, rung in answers if answer not in WENT)
    met = None
    if control.bar is not None:
        side, bar = control.bar
        met = share >= bar if side == "least" else share <= bar
    return {
        "control": control.name,
        "target": control.target,
        "realised": None if seen is None else round(seen, 3),
        "lag": control.lag,
        "push": push,
        "seeds": len(answers),
        "share": share,
        "bar": control.bar,
        "met": met,
        "stopped": dict(stopped.most_common()),
        "faults": sum(answer == "FAULT" for answer, _ in answers),  #: a broken test, never a no
    }


def said(rows: Sequence[dict[str, Any]], record: Path) -> str:
    """The set's lines, one a control, and its closing `SET` line for his phone."""
    out = [
        f"{r['control']} {r['target']} (realised {r['realised']}) lag {r['lag']}: {r['share']:.0%}"
        f" of {r['seeds']} seeds forward, bar {r['bar'] or 'none'}, met {r['met']}, "
        f"first stopped by {r['stopped'] or 'none'}, {r['faults']} FAULT"
        for r in rows
    ]
    delayed = [r["share"] for r in rows if r["target"] == 1.2]  #: lag 0 first, then 1, 5, 20
    falls = all(a >= b for a, b in pairwise(delayed))
    bars = [r["met"] for r in rows if r["met"] is not None]
    out += ["0.5 has no bar: a retail history cannot see so small an edge"]
    closing = f"{sum(map(bool, bars))} of {len(bars)} retail bars met, delays fall: {falls}"
    return "\n".join([*out, f"SET {TAG}: {closing}, record {record}"])


def world(home: Path) -> World:
    """The store's US lines (the market's aside) with `YEARS_LEAST` years of bars and no hole,
    `LINES_LEAST` of them spread evenly by symbol (never the first letters only); refused when
    fewer are held."""
    held = ladder_set_epon.store(home)
    door, known, since = held.make(), market.named(home), END - timedelta(days=365 * YEARS_LEAST)
    chosen: list[Line] = []
    for line in sorted(held.held, key=lambda one: one.symbol):
        if line.venue != VENUE or line == _market():
            continue
        whole = [Cell(RULE, line, ladder.START, END)]
        try:
            ladder_preflight.preflight(whole, door)
        except folds.Gaps:  #: a line with a gap is no control's: the next is taken
            continue
        if door(line)[0].day <= since and not ladder_preflight.holed(whole, door, known):
            chosen.append(line)
    if len(chosen) < LINES_LEAST:
        raise Refused(f"{len(chosen)} US lines of {YEARS_LEAST} years held, under {LINES_LEAST}")
    spread = chosen[:: len(chosen) // LINES_LEAST][:LINES_LEAST]
    return World(tuple(spread), held.pounds, held.make)


def judge(home: Path) -> str:
    """Set POWER on the store's real bars, each seed on the pool: its record written to
    `ladder/POWER.jsonl`, one line a control, and what it said."""
    rows = curve(world(home), CONTROLS, ladder_set_epon.pooled)
    (record := home / FOLDER / RECORD).parent.mkdir(parents=True, exist_ok=True)
    record.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return said(rows, record)
