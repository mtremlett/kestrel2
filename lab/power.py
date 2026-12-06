"""power - THE LADDER'S POWER CURVE, set POWER (O335, his 6 Dec: 'inject an edge into real prices
at several strengths and read the pass rate off'): CONTROLS judged through the whole ladder as
EPON runs it, at basket level, so the ladder's pass rate on a known edge, and on none, is read.

A CONTROL is a line's real bars made again, never a rule: no rule reads tomorrow, so the engine's
future-blind guard is untouched. Each year's days are put in a random order by the seed (NOISE:
vol kept, any edge the rule had gone); an EDGE adds a push to each day's open-to-close move while
the one rule held the bar before, so the rule earns it from its next-open fill; a LATE copy lands
the push `lag` bars after the bar the rule held. The push is CALIBRATED, never nominal: bisected
until the pooled basket's after-cost annual Sharpe, rungs off, reads its target within 10%, or the
control is refused. The bars below are pre-registered in docs/DECISIONS.md before any run.
"""

from __future__ import annotations

import json
import math
import random
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import Decimal, localcontext
from pathlib import Path
from typing import Any

from desk.command import CAPITAL
from desk.lines import LINES, Line
from desk.orders import Settings
from desk.store import Bar
from desk.strategy import ARITHMETIC
from lab import basket, cell, ladder, ladder_set_epon, members, rulebook, rung, verdict
from lab.batch import Bars
from lab.ladder import END, FOLDER, Plan
from lab.ladder_parts import MARKETS
from lab.ladder_survivors import survivors
from lab.ladder_table import NL
from lab.rung import Answer, Rates

RULE = "breakout_20_10"  #: the one long-only published rule every control trades
SHARPES = (0.5, 0.8, 1.2, 1.8)  #: the basket's after-cost annual Sharpes the edges are set to
#: pre-registered: the least share of seeds going forward; 0.5 and 1.8 none, reported
LEAST_SHARE = {1.2: 0.8, 0.8: 0.5}
NOISE_BAR = 0.05  #: pre-registered: the most share of noise seeds going forward
LATE_SHARPE = 1.2  #: the edge whose late copies are judged
LAGS = (1, 5, 20)
SEEDS, NOISE_SEEDS = 20, 100
WITHIN = 0.1  #: the realised Sharpe's farthest from its target, a part of it
FEWEST, YEARS = 40, 15  #: the fewest lines, and years each, the set judges on
GOES = ("INCUBATE", "PASS")
SESSIONS_A_YEAR = 252  #: bars a year, for the annual Sharpe
POWER_RECORD = "POWER.jsonl"
POWER = Plan("POWER", "set POWER: does the ladder pass a known edge, and fail noise?", "POWER")
_TICK = Decimal("0.0001")
MOST_PUSH = 0.02  #: the largest push a held day bisected, before a control is refused
#: the line whose days a basket's sales are booked on, as the retail rung books them
BOOKED_ON = next(one for one in LINES if one.symbol == MARKETS["US"])


class Uncalibrated(ValueError):
    """A control whose push cannot bring the basket's realised Sharpe within 10% of its target."""


@dataclass(frozen=True)
class World:
    """What a control is made on: the real lines' bars, the market's door, the pound rates."""

    book: Mapping[Line, Sequence[Bar]]
    door: Bars  #: the market's bars, and any line the book lacks
    pounds: Rates
    records: Mapping[str, members.Record] = field(default_factory=lambda: members.RECORDS)


def _moves(bars: Sequence[Bar], seed: int) -> list[tuple[date, tuple[Decimal, ...], int]]:
    """Each bar after the first as its day and its move from the close before it (open, high,
    low and close over that close) with its volume, each year's moves in the seed's order."""
    rng = random.Random(seed)  # noqa: S311 - a repeatable control, not a secret
    moves = [
        (tuple(p / a.close for p in (b.open, b.high, b.low, b.close)), b.volume)
        for a, b in zip(bars, bars[1:], strict=False)
    ]
    years: dict[int, list[int]] = {}
    for n, bar in enumerate(bars[1:]):
        years.setdefault(bar.day.year, []).append(n)
    order = [n for ns in years.values() for n in rng.sample(ns, len(ns))]
    return [(bar.day, *moves[n]) for bar, n in zip(bars[1:], order, strict=True)]


def planted(bars: Sequence[Bar], push: float, lag: int, seed: int) -> tuple[Bar, ...]:
    """The CONTROL line: its moves shuffled within each year by the seed, then each bar's close
    raised by the push when the rule held after the bar `lag + 1` before it (push 0: NOISE)."""
    rule, up = rulebook.rule(RULE)(), Decimal(1 + push)
    out = [bars[0]]
    with localcontext(ARITHMETIC):
        held = [rule.step(bars[0], False)]
        for day, ratios, volume in _moves(bars, seed):
            o, h, low, c = (_q(out[-1].close * r) for r in ratios)
            if push and len(held) > lag and held[-1 - lag]:
                c = _q(c * up)
            out.append(Bar(day, o, max(h, c, o), min(low, c, o), c, volume))
            held.append(rule.step(out[-1], held[-1]))
    return tuple(out)


def _q(price: Decimal) -> Decimal:
    """A made price to the ten-thousandth."""
    return price.quantize(_TICK)


def made(world: World, push: float, lag: int, seed: int) -> dict[Line, tuple[Bar, ...]]:
    """Every line of the world made into its control by the seed."""
    return {line: planted(bars, push, lag, seed) for line, bars in world.book.items()}


def sharpe(world: World, book: Mapping[Line, Sequence[Bar]]) -> float:
    """The pooled basket's after-cost annual Sharpe with the rungs off: each line's cell priced
    by the first rung at the desk's pot and broker, pooled, its days set on the market's bars."""
    cells, _ = survivors([RULE], [*book], world.records)
    settings = Settings(CAPITAL)
    priced = [
        rung.judge(cell.run(c, book[c.line]), book[c.line], settings, world.pounds) for c in cells
    ]
    pooled = basket.pool([v for v in priced if v.trades])
    against = basket.Against(BOOKED_ON, world.door(BOOKED_ON), world.pounds)
    days, _ = basket.days(pooled, against)
    return basket.standing(days).sharpe * math.sqrt(SESSIONS_A_YEAR)


def calibrated(world: World, target: float, seed: int = 0) -> tuple[float, float]:
    """The push, and the Sharpe it realised, bisected on the seed's world with the rungs off
    until the Sharpe reads within 10% of the target; refused (`Uncalibrated`) when none does."""

    def read(push: float) -> float:
        return sharpe(world, made(world, push, 0, seed))

    lo, hi, got = 0.0, 0.0005, 0.0
    while hi <= MOST_PUSH and (got := read(hi)) < target:
        lo, hi = hi, hi * 2
    if hi > MOST_PUSH:
        raise Uncalibrated(f"a push of {lo:.2%} a held day reads Sharpe {got:.2f} of {target}")
    push = hi
    for _ in range(30):
        if abs(got / target - 1) <= WITHIN / 4:
            break
        push = (lo + hi) / 2
        got = read(push)
        lo, hi = (push, hi) if got < target else (lo, push)
    if abs(got / target - 1) > WITHIN:
        raise Uncalibrated(f"Sharpe {target}: the nearest push read {got:.2f}, over {WITHIN:.0%}")
    return push, got


def ladder_said(
    world: World, home: Path, book: Mapping[Line, Sequence[Bar]], stem: str
) -> dict[str, Any]:
    """The basket's cell of one control, judged by set EPON's own door and every rung in its own
    plan, beside EPON's: its answer and its rungs' answers in the ladder's order."""
    plan = Plan(f"POWER-{stem}", POWER.question, f"POWER-{stem}")

    def door(line: Line) -> Sequence[Bar]:
        return book[line] if line in book else world.door(line)

    ladder_set_epon.epon(
        home,  #: the set's own home: the greenkeeper's named holes read as EPON reads them
        door,
        world.pounds,
        [*book],
        rules=[RULE],
        go=ladder.run,
        plan=plan,
        records=world.records,
    )
    table = home / FOLDER / "sets" / f"{plan.stem}.json"
    (judged,) = json.loads(table.read_text("utf-8"))["rules"]  # bounded: one rule, its 41 cells
    pooled: dict[str, Any] = next(c for c in judged["cells"] if c["cell"][1] == basket.NAME[0])
    return pooled


def stopped(pooled: Mapping[str, Any]) -> str | None:
    """The rung that stopped the basket, by the one rule (`verdict.answered`): the least HARD gate
    short of PASS, else a SCORED rung's FAIL or FAULT, else its answer; None if it went on."""
    if pooled["answer"] in GOES:
        return None
    said = {name: answer for name, (answer, _) in pooled.get("rungs", {}).items()}
    hard = [n for n in verdict.HARD if said.get(n, "PASS") != "PASS"]  #: the one rule's order
    if hard:
        rank = {**{a.name: a for a in Answer}, "WEAK": Answer.THIN}  #: `verdict.reported`'s WEAK
        return min(hard, key=lambda n: rank[said[n]])
    scored = (n for n in verdict.SCORED if said.get(n) in ("FAIL", "FAULT"))
    return next(scored, str(pooled["answer"]))  #: STOP, or too many WEAK: the scorecard's own


@dataclass(frozen=True)
class Control:
    """A control as the curve judges it: its name, the Sharpe its push is set to (None: noise),
    the bars its push lands late, its seeds and its pre-registered least or most share."""

    name: str
    target: float | None
    lag: int
    seeds: int
    least: float | None = None
    most: float | None = None


CONTROLS = (
    *(Control(f"edge {t}", t, 0, SEEDS, LEAST_SHARE.get(t)) for t in SHARPES),
    *(Control(f"edge {LATE_SHARPE} {n} late", LATE_SHARPE, n, SEEDS) for n in LAGS),
    Control("noise", None, 0, NOISE_SEEDS, most=NOISE_BAR),
)


def row(
    world: World, home: Path, control: Control, push: float, realised: float | None
) -> dict[str, Any]:
    """The control on each of its seeds (1 on: seed 0 calibrated it) through the ladder: the share
    whose basket went forward, the first rung that stopped each of the rest, its bar met or not."""
    stops: Counter[str] = Counter()
    for seed in range(1, control.seeds + 1):
        name = f"{control.name.replace(' ', '-')}-{seed}"
        why = stopped(ladder_said(world, home, made(world, push, control.lag, seed), name))
        stops.update([why] if why else [])
    share = 1 - stops.total() / control.seeds
    met = (control.least is None or share >= control.least) and (
        control.most is None or share <= control.most
    )
    shown = {"realised": realised, "push": push, "share": share, "met": met}
    return {**asdict(control), **shown, "stopped": dict(stops.most_common())}


def curve(world: World, home: Path, controls: Sequence[Control] = CONTROLS) -> str:
    """Every control judged, each its row of `POWER.jsonl` in the ladder's folder, then its
    closing `SET` line: the bars met, and whether the late copies' shares fall as the lag grows."""
    pushes: dict[float, tuple[float, float]] = {}
    rows = []
    for control in controls:
        if control.target is None:
            noise = sharpe(world, made(world, 0.0, 0, 0))  #: seed 0's, as an edge's is read
            rows.append(row(world, home, control, 0.0, noise))
            continue
        try:
            if control.target not in pushes:
                pushes[control.target] = calibrated(world, control.target)
        except Uncalibrated as why:
            rows.append({**asdict(control), "refused": str(why), "met": False})
            continue
        rows.append(row(world, home, control, *pushes[control.target]))
    late = [r["share"] for r in rows if r.get("target") == LATE_SHARPE and "share" in r]
    falls = (
        len(late) > 1
        and late[-1] < late[0]
        and all(a >= b for a, b in zip(late, late[1:], strict=False))
    )
    barred = [r for r in rows if r.get("least") or r.get("most")]
    path = home / FOLDER / POWER_RECORD
    ended = (
        f"SET POWER: {len(rows)} controls, {sum(r['met'] for r in barred)} of {len(barred)} bars "
        f"met, late copies {'fall' if falls else 'DO NOT FALL'} as the lag grows, each control "
        f"one look (EPON charges one a rule), record {path}"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + NL for r in [*rows, {"SET": ended}]), "utf-8")
    return NL.join([*(said(r) for r in rows), ended])


def said(r: Mapping[str, Any]) -> str:
    """A control's line: its share of seeds gone forward beside its bar, what stopped the rest."""
    if "refused" in r:
        return f"{r['name']}: REFUSED, {r['refused']}"
    asked = "none asked" if r["target"] is None else f"Sharpe {r['target']} asked"
    got = f" ({asked}, {r['realised']:.2f} realised)"
    bar = (
        f", at least {r['least']:.0%} asked"
        if r["least"]
        else f", at most {r['most']:.0%} asked"
        if r["most"]
        else ", no bar: reported"
    )
    stops = ", ".join(f"{k} {n}" for k, n in r["stopped"].items()) or "none"
    return (
        f"{r['name']}{got}: {r['share']:.0%} of {r['seeds']} seeds went forward{bar}"
        f"{'' if r['met'] else ' - NOT MET'}; first rung stopping the rest: {stops}"
    )


def judge(home: Path) -> str:
    """Set POWER on the store's bars: its 40 longest-held lines (markets aside), each held 15 years
    before the window's end; a store holding fewer is refused, never judged on less."""
    make, pounds, held = ladder_set_epon.store(home)
    door = make()
    since = date(END.year - YEARS, END.month, END.day)
    long = [(door(line), line) for line in held if line.symbol not in MARKETS.values()]
    kept = sorted((b[0].day, line.symbol, line) for b, line in long if b and b[0].day <= since)
    if len(kept) < FEWEST:
        raise ValueError(f"set POWER: {len(kept)} lines held since {since}; {FEWEST} asked")
    book = {line: door(line) for _, _, line in kept[:FEWEST]}
    return curve(World(book, door, pounds), home)
