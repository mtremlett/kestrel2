"""judge_traded - EACH STRATEGY JUDGED AGAIN ON THE LONDON LINES HE WOULD HOLD, IN POUNDS (RB-400).

The board judges US funds in dollars; a UK account holds the London fund of each kind
(`universe_parts.BROAD`). Here the board's own decisions, made on the US funds, are traded on those
lines at the London close: a line quoted in dollars turned into pounds once, by the ladder's one
rate, each trade charged the dearest London line's costs on the desk's one schedule. The figure
stands beside the dollar one over the same days, and `bought` gives a paper ticket its lines and
prices from this figure alone.

A line that pays its dividends out is read with them in (`universe.LONDON_PAYERS`), or named when
the store lacks them; a day priced in dollars by mistake is left out. A strategy that holds a line
the store lacks, or with under five years of sessions that its US fund may not stand in for
(`judge_standin`), is NOT JUDGED, that line named. The gap between the two figures is split into
the currency, the costs and the lines' own tracking. No rung's answer and no mark is changed."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from math import ceil

import numpy as np
from numpy.typing import NDArray

from desk import orders
from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    judge,
    judge_catalogue,
    judge_costs,
    judge_rung_costs,
    judge_standin,
    universe,
)
from lab import judge_board as jb
from lab.judge_book import FULL, PPM, Costs
from lab.judge_strategies import THE_FOUR, Grid
from lab.judge_years import LAST_YEARS
from lab.universe_parts import BROAD
from lab.worlds import YEAR

Door = Callable[[Line], Sequence[Bar]]
Rates = Mapping[date, Decimal]  #: pounds per dollar, a day
ENOUGH = int(LAST_YEARS * YEAR)  #: the sessions a line must hold: the years the years rung reads
FINE = 100  #: the book is kept in hundredths of a penny, so a line of 3 pounds is not rounded off
_DOLLAR = orders.FEES[("LSE", "USD")]
#: a London trade's costs, every line charged as the dearest is: one quoted in dollars, its least
#: commission read as pounds, with the exchange's and clearing fees and the change of currency
LONDON_COSTS = Costs(
    commission_bp=ceil((_DOLLAR.of_value + _DOLLAR.market + orders.CONVERSION) * FULL),
    minimum=ceil((_DOLLAR.minimum + _DOLLAR.market_least + _DOLLAR.clearing) * 100),
    half_spread_bp=ceil((orders.HALF_SPREAD + orders.SLIPPAGE) * FULL),
)


class _Lacks(ValueError):
    """A line this figure needs that is not held, or not for long enough."""


@dataclass(frozen=True)
class NotJudged:
    """No figure on the traded lines, and why, the line named."""

    why: str

    def words(self) -> str:
        """The row's words."""
        return f"on the London lines in pounds NOT JUDGED: {self.why}"


@dataclass(frozen=True)
class Traded:
    """One strategy's two figures over the same days, each a year, compounded and after costs."""

    dollars: float  #: the US funds in dollars, dividends in, at the board's costs
    pounds: float  #: the London lines in pounds, as traded, at the desk's London costs
    doubled: float  #: the same with every cost doubled, a year, not compounded
    currency: float  #: the gap's part from the pound's moves: the US funds in pounds, less dollars
    costs: float  #: its part from London's costs over the board's, on those same funds
    tracking: float  #: the rest: the London lines themselves, their closing hour and their days
    clears: bool  #: the costs rung's question: a gain with every cost doubled, whole and as its
    #: tenth-size probe, on which a trade's least commission weighs ten times more
    first: date
    last: date
    notes: tuple[str, ...]  #: what the pound figure rests on beyond the lines' own prices

    def words(self) -> str:
        """The row's words: the dollar figure, the pound one beside it, then the gap between."""
        parts = (("currency", self.currency), ("costs", self.costs), ("tracking", self.tracking))
        split = ", ".join(f"{name} {part * 100:+.2f}" for name, part in parts)
        return (
            f"{self.first} to {self.last}, after costs: on the US funds in dollars"
            f" {self.dollars:.2%} a year, on the London lines in pounds {self.pounds:.2%} a year"
            f" (doubled costs {self.doubled:.2%}); the gap in points: {split}; "
            + "".join(f"{note}; " for note in self.notes)
            + f"priced by {orders.BROKER}"
        )


@dataclass(frozen=True)
class Held:
    """One London line's bars as judged, what they rest on, and how many days are its US fund's."""

    line: Line
    bars: Sequence[Bar]
    notes: tuple[str, ...] = ()
    stood_in: int = 0


def london() -> tuple[Line, ...]:
    """The London line of each of the board's ten kinds, in the board's order."""
    listed = {ln.symbol: ln for ln in universe.UNIVERSE if ln.venue == "LSE"}
    return tuple(listed[symbol] for _, symbol in BROAD.values())


def _decided(name: str, door: Door) -> tuple[list[date], Grid, Grid]:
    """The US days, the funds' closes and the strategy's decision at each, as the board makes it:
    on the prices with dividends in, from the last fund's first day."""
    lines = [replace(fund, symbol=fund.symbol + TAG) for fund in jb.funds()]
    held = [list(door(line)) for line in lines]
    start = max(bars[0].day for bars in held)
    held = [[bar for bar in bars if bar.day >= start] for bars in held]
    closes = jb._whole({ln.symbol: b for ln, b in zip(lines, held, strict=True)}, lines)
    grid = THE_FOUR[name](closes) if name in THE_FOUR else judge_catalogue.decided(name, held)
    return [bar.day for bar in held[0]], closes, grid


def asked(us: Sequence[date], decided: Grid, days: Sequence[date]) -> Grid:
    """What each London day holds: the last US decision of an earlier day, since New York closes
    after London; nothing before the first."""
    at = np.searchsorted(np.array(us), np.array(days), side="left")
    return np.vstack([np.zeros((1, decided.shape[1]), dtype=np.int64), decided])[at]


def _as_traded(line: Line, door: Door, rates: Rates) -> list[Bar]:
    """The line's bars as traded, without the days it is priced in dollars."""
    bars = door(line)
    wrong = judge_standin.dollar_days(line, bars, rates)
    return [bar for bar in bars if bar.day not in wrong]


def _own(line: Line, door: Door, rates: Rates) -> Held:
    """The line's own bars: with its dividends in when it pays them out and the store holds them so,
    and without the days it is priced in dollars."""
    notes: list[str] = []
    try:
        bars = door(line)
    except ValueError as why:  #: the door's own word for a line it lacks
        raise _Lacks(str(why)) from why
    if line in universe.LONDON_PAYERS:
        try:
            bars = door(replace(line, symbol=line.symbol + TAG, adjusted=True))
        except ValueError:  #: not kept with dividends yet: as traded, and said
            notes.append(f"{line.symbol}'s dividends not counted")
    if wrong := judge_standin.dollar_days(line, bars, rates):
        bars = [bar for bar in bars if bar.day not in wrong]
        notes.append(f"{len(wrong)} days of {line.symbol} priced in dollars left out")
    return Held(line, bars, tuple(notes))


def _whole(line: Line, fund: Line, door: Door, rates: Rates) -> Held:
    """The line's bars, with its US fund's before them when it has too few and the fund may stand
    in; refused by name when it has too few still."""
    own = _own(line, door, rates)
    if not own.bars:
        raise _Lacks(f"{line.symbol} holds no session")
    if len(own.bars) >= ENOUGH:
        return own
    short = f"{line.symbol} holds {len(own.bars)} sessions from {own.bars[0].day}"
    try:
        twin = door(replace(fund, symbol=fund.symbol + TAG))
        bars, count = judge_standin.joined(line, own.bars, twin, rates)
    except judge_standin.Outside as why:
        raise _Lacks(f"{short}, {ENOUGH} are needed, and {why}") from why
    if len(bars) < ENOUGH:
        raise _Lacks(f"{short}, {len(bars)} with its US fund's, {ENOUGH} are needed")
    return Held(line, bars, own.notes, count)


def _held(kinds: Sequence[int], door: Door, rates: Rates) -> list[Held]:
    """Each kind's London line, refused by name when it may not be judged or ends early."""
    lines, funds = london(), jb.funds()
    every = [_whole(lines[kind], funds[kind], door, rates) for kind in kinds]
    last = max(one.bars[-1].day for one in every)
    if ended := [one.line.symbol for one in every if one.bars[-1].day != last]:
        raise _Lacks(f"{', '.join(ended)} ends before {last}")
    return every


def _notes(held: Sequence[Held], days: Sequence[date]) -> tuple[str, ...]:
    """What the figure rests on: every line's own notes, and each line's stand-in days in it."""
    said = [note for one in held for note in one.notes]
    for one in held:
        own = one.bars[one.stood_in].day
        if count := sum(day < own for day in days):
            said.append(
                f"STAND-IN: {count} of {len(days)} sessions of {one.line.symbol} are its US"
                f" fund's, up to {own} ({count / YEAR:.1f} years)"
            )
    return tuple(said)


def _days(held: Sequence[Sequence[Bar]]) -> list[date]:
    """The London days any of the lines traded, from the first day all of them had begun."""
    start = max(bars[0].day for bars in held)
    return sorted({bar.day for bars in held for bar in bars if bar.day >= start})


def _fine(costs: Costs) -> Costs:
    """The costs with their floor in the book's own unit."""
    return replace(costs, minimum=costs.minimum * FINE)


def _rate(days: Sequence[date], rates: Rates) -> list[int]:
    """Each day's pounds a dollar in the book's millionths; a day with none is refused."""
    if lost := next((day for day in days if day not in rates), None):
        raise _Lacks(f"the dollar has no pound rate on {lost}")
    return [round(rates[day] * PPM) for day in days]


def in_pounds(
    lines: Sequence[Line], held: Sequence[Sequence[Bar]], asks: Grid, rates: Rates
) -> judge_costs.Read:
    """The book of `asks` (a London day by line) on the lines' closes: each day's rate turns a
    dollar price into pounds once; a line with no bar that day is shut, never filled."""
    days = _days(held)
    shape = (len(days), len(lines))
    closes, rate = np.zeros(shape, dtype=np.int64), np.full(shape, PPM, dtype=np.int64)
    for n, (line, bars) in enumerate(zip(lines, held, strict=True)):
        at = {bar.day: bar.close for bar in bars}
        closes[:, n] = [round(at.get(day, Decimal(0)) * 100 * FINE) for day in days]
        if line.currency == "USD":
            rate[:, n] = _rate(days, rates)
    capital = judge.CAPITAL * FINE
    return judge_costs.read(closes, asks, capital, _fine(LONDON_COSTS), rate, closes > 0)


def _on_us_funds(
    us: Sequence[date], closes: Grid, decided: Grid, span: tuple[date, date], rates: Rates
) -> tuple[float, float, float]:
    """The strategy on the US funds over the same days, a year: the board's own dollar figure, the
    same turned into pounds, and that again at London's costs."""
    held = np.vstack([np.zeros((1, decided.shape[1]), dtype=np.int64), decided[:-1]])
    on: NDArray[np.bool_] = np.array([span[0] <= day <= span[1] for day in us])
    grid, asks = closes[on] * FINE, held[on]
    rate = np.repeat(_rate([d for d in us if span[0] <= d <= span[1]], rates), grid.shape[1])

    def yearly(costs: Costs, pounds: bool) -> float:
        by = rate.reshape(grid.shape) if pounds else None
        got = judge_costs.read(grid, asks, judge.CAPITAL * FINE, _fine(costs), by)
        return _yearly(got, len(grid))

    return yearly(Costs(), False), yearly(Costs(), True), yearly(LONDON_COSTS, True)


def _yearly(got: judge_costs.Read, days: int) -> float:
    """The board's compounded yearly figure, of a book kept in hundredths of a penny."""
    return jb.compounded(replace(got, gain=got.gain / FINE), days)


def read(name: str, door: Door, rates: Rates) -> Traded | NotJudged:
    """One strategy's dollar figure and its figure on the London lines it would hold, over the same
    days; NOT JUDGED, the line named, when one it has ever held is lacking or too short."""
    us, closes, decided = _decided(name, door)
    kinds = np.flatnonzero(decided.any(axis=0))
    if not kinds.size:
        return NotJudged("it never holds anything")
    try:
        held = _held([int(kind) for kind in kinds], door, rates)
        lines, bars = [one.line for one in held], [one.bars for one in held]
        days = _days(bars)
        asks = asked(us, decided[:, kinds], days)
        got = in_pounds(lines, bars, asks, rates)
        probe = in_pounds(lines, bars, asks // judge_rung_costs.PROBE, rates)
        funds = _on_us_funds(us, closes, decided, (days[0], days[-1]), rates)
    except _Lacks as why:
        return NotJudged(str(why))
    dollars, turned, costed = funds
    pounds = _yearly(got, len(days))
    marks = dict(judge_rung_costs.COSTS.marks)
    return Traded(
        dollars=dollars,
        pounds=pounds,
        doubled=got.doubled * YEAR / (judge.CAPITAL * FINE),
        currency=turned - dollars,
        costs=costed - turned,
        tracking=pounds - costed,
        clears=all(judge_rung_costs.stands(book, marks) for book in (got, probe)),
        first=days[0],
        last=days[-1],
        notes=_notes(held, days),
    )


def beside(rows: Sequence[str], door: Door, pounds: Callable[[], Rates]) -> tuple[str, ...]:
    """The board's rows, each strategy's with its figure on the traded lines after its own words;
    a row of no strategy (simply holding, or a rule skipped) is left as it is. A store without the
    pound costs the board none of its own words: the second figure alone is NOT JUDGED."""
    try:
        rates = pounds()
    except LookupError as why:
        lacking = NotJudged(str(why)).words()
        return tuple(f"{row}; {lacking}" if jb.FINAL in row else row for row in rows)
    out = []
    for row in rows:
        name, _, said = row.partition(": ")
        judged = jb.FINAL in said
        out.append(f"{row}; {read(name, door, rates).words()}" if judged else row)
    return tuple(out)


def bought(
    name: str, weights: Sequence[int], door: Door, rates: Rates
) -> tuple[tuple[Line, Bar, int], ...]:
    """What a paper ticket of `name` may buy: for each kind its last decision holds (`weights`), the
    London line, its last bar and the weight. Refused by name unless the figure on those lines is
    judged and is still a gain with every cost doubled, whole and at the costs rung's tenth: the
    dollar figure alone never makes a ticket."""
    got = read(name, door, rates)
    if isinstance(got, NotJudged) or not got.clears:
        raise ValueError(f"{name}: no paper ticket, {got.words()}")
    return tuple(
        (line, _as_traded(line, door, rates)[-1], int(weight))
        for line, weight in zip(london(), weights, strict=True)
        if weight > 0
    )
