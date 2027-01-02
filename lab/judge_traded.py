"""judge_traded - EACH STRATEGY JUDGED AGAIN ON THE LONDON LINES HE WOULD HOLD, IN POUNDS (RB-400).

The board judges US funds in dollars; a UK account holds the London fund of each kind
(`universe_parts.BROAD`). Here the board's own decisions, made on the US funds, are traded on those
lines at the London close: a line quoted in dollars turned into pounds once, by the ladder's one
rate, each trade charged its own type of line's costs in the desk's one table. The figure
stands beside the dollar one over the same days, and `bought` gives a paper ticket its lines and
prices from this figure alone.

A strategy that holds a line the store lacks, or with under five years of sessions, is NOT JUDGED,
that line named. A London line is read kept with its dividends added back when the store has
that twin; else as traded, named as its dividends not counted, which only lowers the figure.
No rung's answer and no mark is changed here."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

import numpy as np
from numpy.typing import NDArray

from desk import orders
from desk.lines import TAG, Line
from desk.store import Bar
from lab import card_board, find_row, judge, judge_costs, judge_rung_costs, universe
from lab import judge_board as jb
from lab.judge_book import PPM, Costs, How, each, table
from lab.judge_strategies import Grid
from lab.judge_years import LAST_YEARS
from lab.universe_parts import BROAD
from lab.worlds import YEAR

Door = Callable[[Line], Sequence[Bar]]
Rates = Mapping[date, Decimal]  #: pounds per dollar, a day
ENOUGH = int(LAST_YEARS * YEAR)  #: the sessions a line must hold: the years the years rung reads
FINE = 100  #: the book is kept in hundredths of a penny, so a line of 3 pounds is not rounded off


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
    doubled: float  #: the pound figure again with every cost doubled, made a year the same way
    currency: float  #: how the dollar moved against the pound, a year
    clears: bool  #: the costs rung's question: a gain with every cost doubled, whole and as its
    #: tenth-size probe, on which a trade's least commission weighs ten times more
    first: date
    last: date
    uncounted: tuple[str, ...] = ()  #: the London lines read as traded, their dividends not in

    def _missing(self, said: str) -> str:
        """The words naming the lines whose dividends are not counted, none when all are."""
        return f", {said} dividends not counted" if self.uncounted else ""

    def words(self) -> str:
        """The row's words: the dollar figure, then the pound one beside it."""
        said = ", ".join(f"{symbol}'s" for symbol in self.uncounted)
        return (
            f"{self.first} to {self.last}, after costs: on the US funds in dollars"
            f" {self.dollars:.2%} a year, on the London lines in pounds {self.pounds:.2%} a year"
            f" (doubled costs {self.doubled:.2%}{self._missing(said)}, the dollar moved"
            f" {self.currency:.2%} a year against the pound), priced by {orders.BROKER}"
        )


def london() -> tuple[Line, ...]:
    """The London line of each of the board's ten kinds, in the board's order."""
    listed = {ln.symbol: ln for ln in universe.UNIVERSE if ln.venue == "LSE"}
    return tuple(listed[symbol] for _, symbol in BROAD.values())


def _decided(name: str, door: Door) -> tuple[list[date], Grid, Grid, How | None]:
    """The US days, the funds' closes, the strategy's decision at each and how it trades,
    as the board makes it: on the prices with dividends in, from the last fund's first day."""
    lines = [replace(fund, symbol=fund.symbol + TAG) for fund in jb.funds()]
    held = [list(door(line)) for line in lines]
    start = max(bars[0].day for bars in held)
    held = [[bar for bar in bars if bar.day >= start] for bars in held]
    closes = jb._whole({ln.symbol: b for ln, b in zip(lines, held, strict=True)}, lines)
    days = [bar.day for bar in held[0]]
    return days, closes, *jb.decide(name, held, closes, days)[:2]


def asked(us: Sequence[date], decided: Grid, days: Sequence[date]) -> Grid:
    """What each London day holds: the last US decision of an earlier day, since New York closes
    after London; nothing before the first."""
    at = np.searchsorted(np.array(us), np.array(days), side="left")
    return np.vstack([np.zeros((1, decided.shape[1]), dtype=np.int64), decided])[at]


def _held(lines: Sequence[Line], door: Door) -> tuple[list[Sequence[Bar]], tuple[str, ...]]:
    """Each line's bars, its dividend twin when the store keeps one long enough, else as traded
    (named); refused by name when it has none, too few, or stops before the others."""
    every, bare = [], []
    for line in lines:
        try:
            bars = door(line)
        except ValueError as why:  #: the door's own word for a line it lacks
            raise _Lacks(str(why)) from why
        if len(bars) < ENOUGH:
            since = f" from {bars[0].day}" if bars else ""
            raise _Lacks(f"{line.symbol} holds {len(bars)} sessions{since}, {ENOUGH} are needed")
        try:
            twin = door(replace(line, symbol=line.symbol + TAG))
        except ValueError:  #: the door's own word for a twin it lacks
            twin = ()
        if len(twin) >= ENOUGH and twin[-1].day >= bars[-1].day:
            bars = twin
        else:
            bare.append(line.symbol)
        every.append(bars)
    last = max(bars[-1].day for bars in every)
    if ended := [ln.symbol for ln, b in zip(lines, every, strict=True) if b[-1].day != last]:
        raise _Lacks(f"{', '.join(ended)} ends before {last}")
    return every, tuple(bare)


def _days(held: Sequence[Sequence[Bar]]) -> list[date]:
    """The London days any of the lines traded, from the first day all of them had begun."""
    start = max(bars[0].day for bars in held)
    return sorted({bar.day for bars in held for bar in bars if bar.day >= start})


def _fine(costs: Costs) -> Costs:
    """The costs with their floor in the book's own unit."""
    return replace(costs, minimum=costs.minimum * FINE)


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
            if lost := next((day for day in days if day not in rates), None):
                raise _Lacks(f"{line.symbol} has no pound rate on {lost}")
            rate[:, n] = [round(rates[day] * PPM) for day in days]
    capital = judge.CAPITAL * FINE
    costs = each([_fine(Costs(*table(line))) for line in lines])
    return judge_costs.read(closes, asks, capital, costs, rate, closes > 0)


def _in_dollars(
    us: Sequence[date], closes: Grid, decided: Grid, how: How | None, first: date, last: date
) -> float:
    """The board's own dollar figure from `first` to `last`, a year: its costs, its
    trading a session later at the fill it judged."""
    held = np.vstack([np.zeros((1, decided.shape[1]), dtype=np.int64), decided[:-1]])
    on: NDArray[np.bool_] = np.array([first <= day <= last for day in us])
    capital = judge.CAPITAL * FINE
    if how is not None and how.fills is not None:
        how = replace(how, fills=how.fills[on] * FINE)
    got = judge_costs.read(closes[on] * FINE, held[on], capital, _fine(Costs()), how=how)
    return _yearly(got, int(on.sum()))


def _yearly(got: judge_costs.Read, days: int) -> float:
    """The board's compounded yearly figure, of a book kept in hundredths of a penny: `got.gain` is
    the mean gain a day (`judge_costs`), so its days are what turn it into the whole window's."""
    return jb.compounded(replace(got, gain=got.gain / FINE), days)


def read(name: str, door: Door, rates: Rates) -> Traded | NotJudged:
    """One strategy's dollar figure and its figure on the London lines it would hold, over the same
    days; NOT JUDGED, the line named, when one it has ever held is lacking or too short, and for a
    faithful card's row, which trades its own funds and never the board's ten kinds."""
    if name in card_board.names() or find_row.is_find(name):
        return NotJudged(
            "a card's row or a find trades its own funds, and no London line is chosen for them"
        )
    us, closes, decided, how = _decided(name, door)
    kinds = np.flatnonzero(decided.any(axis=0))
    if not kinds.size:
        return NotJudged("it never holds anything")
    lines = [london()[kind] for kind in kinds]
    try:
        held, bare = _held(lines, door)
        days = _days(held)
        asks = asked(us, decided[:, kinds], days)
        got = in_pounds(lines, held, asks, rates)
        probe = in_pounds(lines, held, asks // judge_rung_costs.PROBE, rates)
        if lost := [day for day in (days[0], days[-1]) if day not in rates]:
            raise _Lacks(f"the dollar has no pound rate on {lost[0]}")
    except _Lacks as why:
        return NotJudged(str(why))
    marks = dict(judge_rung_costs.COSTS.marks)
    return Traded(
        dollars=_in_dollars(us, closes, decided, how, days[0], days[-1]),
        pounds=_yearly(got, len(days)),
        doubled=_yearly(replace(got, gain=got.doubled), len(days)),
        currency=float(rates[days[-1]] / rates[days[0]]) ** (YEAR / len(days)) - 1,
        clears=all(judge_rung_costs.stands(book, marks) for book in (got, probe)),
        first=days[0],
        last=days[-1],
        uncounted=bare,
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
    return tuple(
        (line, door(line)[-1], int(weight))
        for line, weight in zip(london(), weights, strict=True)
        if weight > 0
    )
