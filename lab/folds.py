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
Thirty trades are asked of every fold. A fold with no trade at all is worst: the history
was cut too fine for the rule to trade in each part, a fault in the test. Then a fold that
failed on enough trades; then one with too few, which is not enough evidence and never a
fail; then one that passed. Among folds of one answer, the worst is the one whose
out-of-sample trades stand the fewest standard errors above nothing, a fold with under two
trades standing lowest. The strategy passes this rung when that fold passes the first
rung, which is every fold passing it. A fold is no trial: nothing is picked from it, so the
ladder's luck rung counts none (`lab/ladder.py`); `Folded.trials` only hands a caller the
out-of-sample verdicts, for `lab/luck.py` to correct if that caller picks among them.

THE LADDER'S OWN FOLDS are `pool`: the last YEARS whole calendar years of a window, the rule's
trades pooled over all its lines in each, and the answer taken on the worst year as the
ladder's spec writes it (`lab/ladder.py`). A year is an ordinary cell too: a trade still held at
31 December is the first rung's, marked open there. A line in dollars with no pound rate on a day
of a stretch is left out of that stretch alone and named, never the rule's folds stopped (O314;
DECISIONS 15 Nov: a line with a day with no rate is left out of the pool).
An author's figure on file is handed on to every cell (`reproduced`), so a rule with one is
folded like any other.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, localcontext
from typing import Generic, Protocol, TypeVar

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

    @property
    def trials(self) -> tuple[Verdict, ...]:
        """Every fold's out-of-sample verdict, for a caller that picks among them to correct."""
        return tuple(fold.outside for fold in self.folds)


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
    unrated: tuple[str, ...] = ()  #: the lines left out of the year or its history: no rate


@dataclass(frozen=True)
class Pooled:
    """The rule's years, pooled over its lines, and the one answer on the worst of them."""

    years: tuple[Year, ...]  #: oldest first

    @property
    def worst(self) -> Year:
        """The year judged on; of two equally bad, the older."""
        return min(self.years, key=lambda y: rung.standing(y.answer, y.t))

    @property
    def answer(self) -> Answer:
        """The worst year's answer: the rule's, on every line."""
        return self.worst.answer

    @property
    def reason(self) -> str:
        """The worst year named, with its pooled figures and the history before it."""
        w = self.worst
        return (
            f"the worst of {len(self.years)} yearly folds, {w.year}: {w.trades} trades pooled "
            f"over {w.lines} lines, their mean day {_t(w.t)} standard errors from nothing; "
            f"on the history before it, {_t(w.before)}"
            + "".join(f"; left out, {why}" for why in dict.fromkeys(self.unrated))
        )

    @property
    def unrated(self) -> tuple[str, ...]:
        """Every line left out of a year or its history for want of a rate, oldest year first."""
        return tuple(why for y in self.years for why in y.unrated)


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
    left out), walked forward over the last `count` whole calendar years before the latest
    line's end. Each line is folded on its own window: it joins a year only if its end is not
    before that year's close, and where every day it reads has a rate. In each year every
    line's trades bought inside it are pooled, and its days summed over the lines as the market
    rung marks them, so trades held together are not bets apart. With 30 judged trades or more a
    year passes if its mean day earned after costs, fails at 2 standard errors under nothing and
    is in doubt between; fewer is THIN, none a FAULT."""
    if len({c.strategy for c, _ in cells}) != 1:
        raise ValueError("pooled cells must be one rule's")
    last = max(
        c.end.year if c.end >= date(c.end.year, 12, 31) else c.end.year - 1 for c, _ in cells
    )
    first = last - count + 1
    if count < 1 or min(c.start for c, _ in cells) > date(first, 1, 1):
        raise ValueError(f"{cells[0][0].strategy}: no {count} whole years of history to fold")

    def year(y: int) -> Year:
        inside = _stretch(cells, None, date(y - 1, 12, 31), settings, rates, reproduced)
        out = _stretch(cells, date(y, 1, 1), date(y, 12, 31), settings, rates, reproduced)
        unrated = tuple(dict.fromkeys((*out[4], *inside[4])))
        return Year(y, out[0], out[1], out[2], inside[2], _answer(*out[1:4]), unrated)

    return Pooled(tuple(year(y) for y in range(first, last + 1)))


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
    if not trades:
        return Answer.FAULT
    if t is None or trades < rung.MIN_TRADES:
        return Answer.THIN
    return Answer.PASS if mean > 0 else rung.band(t)


def _unrated(part: Cell, bars: Sequence[Bar], rates: Rates) -> str | None:
    """Why the line cannot be priced over the part: its first day `rung.rate` refuses."""
    for bar in (b for b in bars if part.start <= b.day <= part.end):
        try:
            rung.rate(part.line, rates, bar.day)
        except ValueError as gap:  #: named, never passed over: the year's and the reason's
            return str(gap)
    return None


def _part(c: Cell, bars: Sequence[Bar], start: date | None, end: date) -> Cell | None:
    """The line's cell over [start (its own where None), end]; None where it has no bar there,
    or ends before a year's close."""
    begin = c.start if start is None else max(start, c.start)
    stop = min(end, c.end)
    if (start is not None and stop < end) or not any(begin <= b.day <= stop for b in bars):
        return None
    return Cell(c.strategy, c.line, begin, stop)


def _stretch(
    cells: Sequence[tuple[Cell, Sequence[Bar]]],
    start: date | None,
    end: date,
    settings: Settings,
    rates: Rates,
    reproduced: Sequence[Reproduction],
) -> tuple[int, int, Decimal | None, Decimal, tuple[str, ...]]:
    """Lines pooled, judged trades, the mean day in standard errors, the mean day, and the lines
    left out for want of a rate, over [start (each cell's own where None), end], each line cut as
    an ordinary cell."""
    gains: defaultdict[date, Decimal] = defaultdict(Decimal)
    lines = trades = 0
    unrated: list[str] = []
    for c, bars in cells:
        if (part := _part(c, bars, start, end)) is None:
            continue
        begin = part.start
        if why := _unrated(part, bars, rates):
            unrated.append(why)
            continue
        verdict = rung.judge(cell.run(part, bars), bars, settings, rates, reproduced)
        lines, trades = lines + 1, trades + len(verdict.trades)
        for bar in cell.shown(part, bars):
            if bar.day >= begin:
                gains[bar.day] += Decimal(0)
        for day, made in market.daily(
            verdict.trades, cell.shown(part, bars), c.line, rates
        ).items():
            gains[day] += made
    if not trades:
        return lines, 0, None, Decimal(0), tuple(unrated)
    with localcontext(ARITHMETIC):
        days = list(gains.values())
        mean = sum(days, Decimal(0)) / len(days)
        return lines, trades, rung.standard_errors(days), mean, tuple(unrated)
