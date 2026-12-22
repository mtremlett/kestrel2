"""judge_traded - EACH STRATEGY JUDGED AGAIN ON THE LONDON LINES HE WOULD HOLD, IN POUNDS (RB-400).

The board judges US funds in dollars; a UK account holds the London fund of each kind
(`universe_parts.BROAD`). Here the board's own decisions, made on the US funds, are traded on those
lines at the London close: a line quoted in dollars turned into pounds once, by the ladder's one
rate, each trade charged the dearest London line's costs on the desk's one schedule. The figure
stands beside the dollar one over the same days, and `bought` gives a paper ticket its lines and
prices from this figure alone.

A line that pays its dividends out is read with them in (`universe.LONDON_PAYERS`), or named when
the store lacks them; a day priced in dollars by mistake is left out. A strategy that holds a line
the store lacks, with under five years of sessions or whose prices change scale is NOT JUDGED, that
line named. XMWX, too young, is held as four older London lines (`judge_basket`) while they stay
inside a tolerance against it. The gap between the two figures is split into the currency, the
costs and the lines' own tracking. No rung's answer and no mark is changed."""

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
    judge_basket,
    judge_catalogue,
    judge_costs,
    judge_rung_costs,
    universe,
    universe_parts,
)
from lab import judge_board as jb
from lab.judge_basket import Lacks
from lab.judge_book import FULL, PPM, Costs
from lab.judge_strategies import THE_FOUR, Grid
from lab.judge_years import LAST_YEARS
from lab.universe_parts import BROAD
from lab.worlds import YEAR

Door = Callable[[Line], Sequence[Bar]]
Rates = Mapping[date, Decimal]  #: pounds per dollar, a day
#: the one line too young to be judged, developed shares outside the US: held as the basket
BASKET_FOR = next(ln for ln in universe.UNIVERSE if (ln.symbol, ln.venue) == ("XMWX", "LSE"))
ENOUGH = int(LAST_YEARS * YEAR)  #: the sessions a line must hold: the years the years rung reads
FINE = 100  #: the book is kept in hundredths of a penny, so a line of 3 pounds is not rounded off
_DOLLAR = orders.FEES[("LSE", "USD")]
#: a London trade's costs, every line charged as the dearest is: one quoted in dollars, with the
#: exchange's and clearing fees and the change of currency. Its least commission, 1.70 dollars, is
#: read as 1.70 pounds on purpose: dearer than the truth, never cheaper
LONDON_COSTS = Costs(
    commission_bp=ceil((_DOLLAR.of_value + _DOLLAR.market + orders.CONVERSION) * FULL),
    minimum=ceil((_DOLLAR.minimum + _DOLLAR.market_least + _DOLLAR.clearing) * 100),
    half_spread_bp=ceil((orders.HALF_SPREAD + orders.SLIPPAGE) * FULL),
)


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
    doubled: float  #: the pound figure again with every cost doubled, made a year the same way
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
        split = f"currency {self.currency * 100:+.2f}, costs {self.costs * 100:+.2f}"
        return (
            f"{self.first} to {self.last}, after costs: on the US funds in dollars"
            f" {self.dollars:.2%} a year, on the London lines in pounds {self.pounds:.2%} a year"
            f" (doubled costs {self.doubled:.2%}); the gap in points: {split}, tracking"
            f" {self.tracking * 100:+.2f}; "
            + "".join(f"{note}; " for note in self.notes)
            + f"priced by {orders.BROKER}"
        )


@dataclass(frozen=True)
class Held:
    """One London line's bars as judged, its last as traded, and what they rest on."""

    line: Line
    bars: Sequence[Bar]
    last: Bar
    notes: tuple[str, ...]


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


def _own(line: Line, door: Door, rates: Rates) -> Held:
    """The line's own bars: with its dividends in when it pays them out and the store holds them so,
    and without the days it is priced in dollars."""
    try:
        bars = judge_basket.put_right(line, door(line))
    except ValueError as why:  #: the door's own word for a line it lacks
        raise Lacks(str(why)) from why
    wrong = judge_basket.dollar_days(line, bars, rates)
    notes = [f"{len(wrong)} days of {line.symbol} priced in dollars left out"] if wrong else []
    if not (traded := [bar for bar in bars if bar.day not in wrong]):
        raise Lacks(f"{line.symbol} holds no session")
    bars = traded
    if line in universe.LONDON_PAYERS:
        try:
            twin = door(replace(line, symbol=line.symbol + TAG, adjusted=True))
            bars = [bar for bar in twin if bar.day not in wrong]
        except ValueError:  #: not kept with dividends yet
            bars = []
        if not bars:  #: as traded, and said
            bars = traded
            notes.append(f"{line.symbol}'s dividends not counted")
    run = universe_parts._history(tuple(bars), line)  #: the research list's rule
    if run.bars[-1].day != bars[-1].day:
        cut = ", ".join(map(str, run.rescaled))
        raise Lacks(f"{line.symbol}'s prices change scale on {cut}, so they are not one history")
    return Held(line, run.bars, traded[-1], tuple(notes))


def lines_of(kind: int) -> tuple[Line, ...]:
    """The London line or lines a kind is held as: its own, or the basket for the one too young."""
    line = london()[kind]
    return universe.BASKET if line == BASKET_FOR else (line,)


def _pounds(held: Sequence[Held], rates: Rates) -> list[dict[date, Decimal]]:
    """Each line's closes in pounds."""
    return [judge_basket.in_pounds(one.line, one.bars, rates) for one in held]


def _basket_stands(held: Sequence[Held], door: Door, rates: Rates) -> str:
    """The note of a kind held as the basket, refused with its figures outside the tolerance."""
    (own,) = _pounds([_own(BASKET_FOR, door, rates)], rates)
    fit = judge_basket.compare(own, judge_basket.worth(_pounds(held, rates)))
    if not fit.inside():
        raise Lacks(f"the basket may not stand for {BASKET_FOR.symbol}, {fit.words()}")
    named = "+".join(line.symbol for line in universe.BASKET)
    held_as = f"{BASKET_FOR.symbol} held as {named} at November 2026's weights"
    return f"{held_as}, {fit.a_year:+.2%} a year from it"


def _held(kinds: Sequence[int], door: Door, rates: Rates) -> list[list[Held]]:
    """Each kind's London line or lines, refused by name when one is too short or ends early."""
    every = [[_own(line, door, rates) for line in lines_of(kind)] for kind in kinds]
    for one in (one for kind in every for one in kind):
        if len(one.bars) < ENOUGH:
            short = f"{one.line.symbol} holds {len(one.bars)} sessions from {one.bars[0].day}"
            raise Lacks(f"{short}, {ENOUGH} are needed")
    ends = {one.line.symbol: one.bars[-1].day for kind in every for one in kind}
    if ended := [name for name, day in ends.items() if day != max(ends.values())]:
        raise Lacks(f"{', '.join(ended)} ends before {max(ends.values())}")
    return every


def _spread(asks: Grid, held: Sequence[Sequence[Held]], days: Sequence[date], rates: Rates) -> Grid:
    """Each kind's ask as its lines': a basket's shared as its parts stand that day, so its resets
    and its every line's costs are charged in the one book."""
    out = [
        ask[:, None] * (judge_basket.parts(_pounds(kind, rates), days) if len(kind) > 1 else 1)
        for ask, kind in zip(asks.T, held, strict=True)
    ]
    return np.hstack(out).astype(np.int64)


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
        raise Lacks(f"the dollar has no pound rate on {lost}")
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
    """The board's compounded yearly figure, of a book kept in hundredths of a penny: `got.gain` is
    the mean gain a day (`judge_costs`), so its days are what turn it into the whole window's."""
    return jb.compounded(replace(got, gain=got.gain / FINE), days)


def read(name: str, door: Door, rates: Rates) -> Traded | NotJudged:
    """One strategy's dollar figure and its figure on the London lines it would hold, over the same
    days; NOT JUDGED, the line named, when one it has ever held is lacking or too short."""
    us, closes, decided = _decided(name, door)
    kinds = np.flatnonzero(decided.any(axis=0))
    if not kinds.size:
        return NotJudged("it never holds anything")
    try:
        by_kind = _held([int(kind) for kind in kinds], door, rates)
        notes = [_basket_stands(kind, door, rates) for kind in by_kind if len(kind) > 1]
        held = [one for kind in by_kind for one in kind]
        lines, bars = [one.line for one in held], [one.bars for one in held]
        days = _days(bars)
        asks = _spread(asked(us, decided[:, kinds], days), by_kind, days, rates)
        got = in_pounds(lines, bars, asks, rates)
        probe = in_pounds(lines, bars, asks // judge_rung_costs.PROBE, rates)
        dollars, turned, costed = _on_us_funds(us, closes, decided, (days[0], days[-1]), rates)
    except Lacks as why:
        return NotJudged(str(why))
    pounds = _yearly(got, len(days))
    marks = dict(judge_rung_costs.COSTS.marks)
    return Traded(
        dollars=dollars,
        pounds=pounds,
        doubled=_yearly(replace(got, gain=got.doubled), len(days)),
        currency=turned - dollars,
        costs=costed - turned,
        tracking=pounds - costed,
        clears=all(judge_rung_costs.stands(book, marks) for book in (got, probe)),
        first=days[0],
        last=days[-1],
        notes=(*(note for one in held for note in one.notes), *notes),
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
    London line, its last bar and the weight. The bar is as the line is quoted, in `line.currency`:
    the ticket turns a dollar one into pounds, once, as the desk sizes any order. Refused
    by name unless the figure on those lines is judged and is still a gain with every cost doubled,
    whole and at the costs rung's tenth: the dollar figure alone never makes a ticket."""
    got = read(name, door, rates)
    if isinstance(got, NotJudged) or not got.clears:
        raise ValueError(f"{name}: no paper ticket, {got.words()}")
    buys = [
        (line, _own(line, door, rates).last, int(weight) * part // sum(parts))
        for kind, weight in enumerate(weights)
        if weight > 0
        for lines in (lines_of(kind),)
        for parts in (judge_basket.WEIGHTS if len(lines) > 1 else (1,),)
        for line, part in zip(lines, parts, strict=True)
    ]
    if barred := [ln.symbol for ln, _, _ in buys if ln.symbol in judge_basket.ISA_UNCONFIRMED]:
        raise ValueError(f"{name}: no paper ticket, no ISA page seen for {', '.join(barred)}")
    return tuple(buys)
