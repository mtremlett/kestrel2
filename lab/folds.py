"""folds - THE LADDER'S FOLDS RUNG: a strategy is believed only where it earned on history
that no choice of it had seen, and it is judged on the worst such stretch.

A window's bars are cut into equal parts, oldest first. The first part is in-sample only:
the history a chooser starts with. Every later part is a fold, and each fold is judged twice
by the first rung (`lab/rung.py`), after the broker's costs: out-of-sample, on the fold
alone, and in-sample, on everything in the window before it, which is all a chooser could
have known the day the fold began. The two stand side by side, fold by fold.

Each is an ordinary cell (`lab/cell.py`), so the rule is shown no bar after its cell's end and
a trade bought before its start is not its own. A trade still held at a fold's end is the first
rung's: marked open, sold at the fold's last close with a sale's costs (`lab/rung.py`).

The verdict is given on the worst fold, and it is that fold's own answer (`rung.Answer`).
Thirty trades are asked of every fold. A fold that failed on enough trades is worst; then one
with too few, none among them, which is not enough evidence and never a fail (his 11 Dec); then
one that passed. Among folds of one answer, the worst is the one whose out-of-sample trades
stand the fewest standard errors above nothing, a fold with under two trades standing lowest.
The strategy passes this rung when every fold passes the first rung. A fold is no trial: nothing
is picked from it, so the ladder's luck rung is handed none (`lab/ladder.py`).

THE LADDER'S OWN FOLDS are `pool`: the last YEARS whole calendar years of a window, the rule's
trades pooled over all its lines in each, and the answer taken on the worst year as the
ladder's spec writes it (`lab/ladder.py`). Each line is judged once, over its whole window, and
its daily marks split by calendar year: a trade held over New Year is marked in both, its sale and
its costs counted once, on the day it was sold (O314). A line with a day in its window that has no
pound rate is left out of the pool and named, never the rule's folds stopped (O314; DECISIONS
15 Nov). An author's figure on file is handed on to every cell (`reproduced`), so a rule with
one is folded like any other.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, localcontext
from typing import Generic, Protocol, TypeVar

from desk.lines import Line
from desk.orders import Settings
from desk.store import Bar
from desk.strategy import ARITHMETIC
from lab import cell, market, rung
from lab.cell import Cell
from lab.reproduce import Reproduction
from lab.rung import Answer, Rates, Verdict

FAULTS_PUBLISHED = Decimal("0.01")  #: the most of a set's answers FAULT with its table published


class Judged(Protocol):
    """What a fold's side must show: the t and the answer the worst fold is chosen by."""

    @property
    def t(self) -> Decimal | None:
        """The mean gain in standard errors; None under two trades."""

    @property
    def answer(self) -> Answer:
        """The first rung's answer."""


J = TypeVar("J", bound=Judged)


@dataclass(frozen=True)
class Fold(Generic[J]):
    """One fold, its two sides side by side."""

    inside: J  #: in-sample: the history before the fold
    outside: J  #: out-of-sample: the fold alone


@dataclass(frozen=True)
class Walked(Generic[J]):
    """The folds of one window, and the one answer on the worst."""

    folds: tuple[Fold[J], ...]  #: oldest first

    def __post_init__(self) -> None:
        if not self.folds:
            raise ValueError("no folds: there is no worst fold to judge on")

    @property
    def worst(self) -> Fold[J]:
        """The fold judged on; of two equally bad, the older."""
        return min(self.folds, key=lambda f: rung.standing(f.outside.answer, f.outside.t))

    @property
    def answer(self) -> Answer:
        """The worst fold's out-of-sample answer: the rung's."""
        return self.worst.outside.answer

    @property
    def passed(self) -> bool:
        """Whether every fold passed."""
        return self.answer is Answer.PASS


YEARS = 5  #: the last whole calendar years of a window are its folds (M6)


@dataclass(frozen=True)
class Folded(Walked[Verdict]):
    """The first rung's folds of a window, judged on the worst; a fold is no trial."""


def cut(window: Cell, bars: Sequence[Bar], folds: int) -> tuple[tuple[Cell, Cell], ...]:
    """Each fold's two cells, in-sample then out-of-sample, oldest fold first: the window's
    bars in folds + 1 equal parts, a fold being each part but the first."""
    days = [bar.day for bar in cell.shown(window, bars) if bar.day >= window.start]
    parts = folds + 1
    if folds < 1 or len(days) < parts:
        raise ValueError(
            f"{window.strategy} on {window.line.symbol}, {window.start} to {window.end}: "
            f"{len(days)} bars cannot be cut into {folds} folds and the part before them"
        )
    edges = [n * len(days) // parts for n in range(1, parts + 1)]
    return tuple(
        (
            Cell(window.strategy, window.line, window.start, days[first - 1]),
            Cell(window.strategy, window.line, days[first], days[after - 1]),
        )
        for first, after in zip(edges, edges[1:], strict=False)
    )


def judge(
    window: Cell,
    bars: Sequence[Bar],
    settings: Settings,
    rates: Rates,
    folds: int,
    reproduced: Sequence[Reproduction] = (),
) -> Folded:
    """The window in folds, each cell run and judged by the first rung on the line's bars;
    each fill at its own day's rate of exchange."""

    def first_rung(c: Cell) -> Verdict:
        return rung.judge(cell.run(c, bars), bars, settings, rates, reproduced)

    return Folded(tuple(Fold(first_rung(i), first_rung(o)) for i, o in cut(window, bars, folds)))


@dataclass(frozen=True)
class Year:
    """One calendar year, the rule's trades pooled over its lines: bought inside it."""

    year: int
    lines: int  #: the lines pooled: those with a bar in the year
    trades: int  #: judged trades, all lines
    t: Decimal | None  #: the mean day in standard errors; None under two days
    before: Decimal | None  #: the same on the history before the year, in-sample
    answer: Answer


@dataclass(frozen=True)
class Pooled:
    """The rule's years, pooled over its lines, and the one answer on the worst of them."""

    years: tuple[Year, ...]  #: oldest first
    traded: int  #: judged trades over every pooled line's whole window, not its years alone
    unrated: tuple[str, ...] = ()  #: each line left out of the pool: its first day with no rate

    @property
    def worst(self) -> Year:
        """The year judged on; of two equally bad, the older."""
        return min(self.years, key=lambda y: rung.standing(y.answer, y.t))

    @property
    def answer(self) -> Answer:
        """The worst year's answer: the rule's, on every line; FAULT when it traded on none of
        them, its code broken or its entry never met (his 11 Dec: "Yes, unless never trades")."""
        return self.worst.answer if self.traded else Answer.FAULT

    @property
    def reason(self) -> str:
        """The worst year named, with its pooled figures and the history before it."""
        w = self.worst
        if not self.traded:
            return "no judged trade on any line of the rule over its window" + _left(self.unrated)
        return (
            f"the worst of {len(self.years)} yearly folds, {w.year}: {w.trades} trades pooled "
            f"over {w.lines} lines, their mean day {_t(w.t)} standard errors from nothing; "
            f"on the history before it, {_t(w.before)}" + _left(self.unrated)
        )


def _t(t: Decimal | None) -> str:
    return "n/a" if t is None else f"{t:.2f}"


def pool(
    cells: Sequence[tuple[Cell, Sequence[Bar]]],
    settings: Settings,
    rates: Rates,
    count: int = YEARS,
    reproduced: Sequence[Reproduction] = (),
) -> Pooled:
    """One rule's whole-window cells, one a line with its bars (the lines that wait already
    left out; here each line with a day of its window no pound rate prices, named), walked
    forward over the last `count` whole calendar years before the latest line's end. Each line
    is folded on its own window: it joins a year only if its end is not before that year's
    close. In each year every line's trades bought inside it are pooled, and its days summed
    over the lines as the market rung marks them, so trades held together are not bets apart.
    With 30 judged trades or more a year passes if its mean day earned after costs, fails at 2
    standard errors under nothing and is in doubt between; fewer is THIN, none among them, but
    no trade on any line over its window is the rule's FAULT."""
    if len({c.strategy for c, _ in cells}) != 1:
        raise ValueError("pooled cells must be one rule's")
    named = {c: why for c, bars in cells if (why := unrated(c, ((c.line, bars),), rates))}
    if not (cells := [(c, bars) for c, bars in cells if c not in named]):
        raise ValueError(f"no line of the rule can be priced: {'; '.join(named.values())}")
    last = max(
        c.end.year if c.end >= date(c.end.year, 12, 31) else c.end.year - 1 for c, _ in cells
    )
    first = last - count + 1
    if count < 1 or min(c.start for c, _ in cells) > date(first, 1, 1):
        raise ValueError(
            f"{cells[0][0].strategy}: no {count} whole years of history to fold"
            + _left(tuple(named.values()))
        )

    folded = {
        y: (_Stretch(None, date(y - 1, 12, 31)), _Stretch(date(y, 1, 1), date(y, 12, 31)))
        for y in range(first, last + 1)
    }
    traded = 0
    for c, bars in cells:  #: one line's marks at a time, summed into each year and let go (O360)
        marked = _marks(c, bars, settings, rates, reproduced)
        traded += len(marked[2])
        for stretch in (s for two in folded.values() for s in two):
            stretch.add(*marked)

    def year(y: int, inside: _Stretch, out: _Stretch) -> Year:
        lines, trades, t, mean = out.figures()
        return Year(y, lines, trades, t, inside.figures()[2], _answer(trades, t, mean))

    years = tuple(year(y, *two) for y, two in folded.items())
    return Pooled(years, traded, tuple(named.values()))


def pool_days(
    days: Sequence[tuple[date, Decimal]],
    bought: Sequence[date],
    lines: int,
    window: tuple[date, date],
    count: int = YEARS,
) -> Pooled:
    """A rule's years read from its one pooled book's dated `days` (a basket's, as the retail rung
    reads them) and the days its trades were `bought`, the `lines` pooled over `window`: the same
    folds as `pool`, no line judged again, each year's days the book's own."""
    start, end = window
    last = end.year if end >= date(end.year, 12, 31) else end.year - 1
    first = last - count + 1
    if count < 1 or start > date(first, 1, 1):
        raise ValueError(f"no {count} whole years of history to fold, the book's from {start}")

    def stretch(begin: date | None, stop: date) -> _Stretch:
        inside = {d: g for d, g in days if (begin is None or begin <= d) and d <= stop}
        n = sum((begin is None or begin <= d) and d <= stop for d in bought)
        return _Stretch(begin, stop, lines if inside else 0, n, defaultdict(Decimal, inside))

    years = list[Year]()
    for y in range(first, last + 1):
        inside, out = stretch(None, date(y - 1, 12, 31)), stretch(date(y, 1, 1), date(y, 12, 31))
        n, trades, t, mean = out.figures()
        years.append(Year(y, n, trades, t, inside.figures()[2], _answer(trades, t, mean)))
    return Pooled(tuple(years), len(bought))


def gaps(cells: Iterable[tuple[Cell, Sequence[Bar]]]) -> tuple[str, ...]:
    """Every gap in the pooled lines' inputs over each one's whole window (`market.gaps`), the
    span every rung reads, not the folded years alone: a set with one refuses to start, never a
    FAULT counted as an answer (L20)."""
    return tuple(g for c, bars in cells for g in market.gaps(c.line, bars, c.start, c.end))


class Gaps(Exception):
    """A set refused by its pre-flight: its inputs have gaps, which the one writer mends; the set
    waits for that fill, never judged around it (L20). No ValueError: no cell's `FAILED` takes
    a set's wait for its own fault."""


def preflight(cells: Iterable[tuple[Cell, Sequence[Bar]]]) -> None:
    """The set runner's pre-flight (L20): a set whose inputs have a gap refuses to start
    (`Gaps`), naming how many and the first, so the gap is mended at entry by the one writer,
    never in a rung."""
    if found := gaps(cells):
        many = f"{len(found)} gap" + ("s" if len(found) > 1 else "")
        raise Gaps(f"{many} in the set's inputs: the set refuses to start, first {found[0]}")


def published(faults: int, cells: int) -> bool:
    """Whether a set's table may be published (L20): FAULT in at most `FAULTS_PUBLISHED` of its
    cells. Over it, the faults are the table's news and its passes are not believed."""
    return faults <= FAULTS_PUBLISHED * cells


def _answer(trades: int, t: Decimal | None, mean: Decimal) -> Answer:
    if (first := rung.decide(trades, t)) is Answer.THIN or t is None:
        return first
    return Answer.PASS if mean > 0 else rung.band(t)


def _left(left: tuple[str, ...]) -> str:
    """The lines left out for want of a rate, said in one clause: how many and the first."""
    return f"; {len(left)} left out for want of a rate, first {left[0]}" if left else ""


def unrated(c: Cell, read: Sequence[tuple[Line, Sequence[Bar]]], rates: Rates) -> str | None:
    """Why the lines cannot be priced over the cell's window: the first day `rung.rate` refuses
    one of them a rate of pounds; None when every such day has its rate."""
    for line, bar in ((line, b) for line, bars in read for b in bars if c.start <= b.day <= c.end):
        try:
            rung.rate(line, rates, bar.day)
        except ValueError as gap:  #: named, never passed over: the pool's or the cell's reason
            return str(gap)
    return None


def _marks(
    c: Cell,
    bars: Sequence[Bar],
    settings: Settings,
    rates: Rates,
    reproduced: Sequence[Reproduction],
) -> tuple[Cell, dict[date, Decimal], tuple[date, ...]]:
    """The line judged once over its whole window: what it made each day of the window (a day
    with nothing held, nothing), and the day each judged trade was bought."""
    verdict = rung.judge(cell.run(c, bars), bars, settings, rates, reproduced)
    read = cell.shown(c, bars)
    marks = dict.fromkeys((bar.day for bar in read if bar.day >= c.start), Decimal(0))
    marks.update(market.daily(verdict.trades, read, c.line, rates))
    return c, marks, tuple(p.trade.bought for p in verdict.trades)


@dataclass
class _Stretch:
    """One stretch of a rule's pool, [start (each line's own where None), end]: the lines pooled,
    the trades bought, and the day's gain summed over the lines, each line added and let go."""

    start: date | None
    end: date
    lines: int = 0
    trades: int = 0
    gains: defaultdict[date, Decimal] = field(default_factory=lambda: defaultdict(Decimal))

    def add(self, c: Cell, marks: dict[date, Decimal], bought: tuple[date, ...]) -> None:
        """One line's whole-window marks on the stretch's days, and its trades bought in it."""
        begin = c.start if self.start is None else max(self.start, c.start)
        stop = min(self.end, c.end)
        cut = self.start is not None and stop < self.end  #: a line ended inside a fold: not in it
        if cut or not any(begin <= d <= stop for d in marks):
            return
        self.lines += 1
        self.trades += sum(begin <= d <= stop for d in bought)
        for day, made in marks.items():
            if begin <= day <= stop:
                self.gains[day] += made

    def figures(self) -> tuple[int, int, Decimal | None, Decimal]:
        """Lines pooled, trades bought, the mean day in standard errors, and the mean day."""
        if not self.trades:
            return self.lines, 0, None, Decimal(0)
        with localcontext(ARITHMETIC):
            days, n = list(self.gains.values()), self.lines
            return n, self.trades, rung.standard_errors(days), sum(days, Decimal(0)) / len(days)
