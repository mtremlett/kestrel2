"""trawl_board - THE BOARD, TICKER BY TICKER: of one row's settings tried on one line, the one
winner the ladder takes up, or the reason there is none (BT-10, LAD-04, LAD-08, BT-08, B2).

A row's cells on a line are a surface (`lab.plateau`): the winner is the centre of its plateau,
never the best score, and a lone peak is refused however high it stands. The centre is then
judged as the ladder judges anything, after costs: its deflated Sharpe, from the trial count of
the row's whole family (`lab.deflated`), must be believed; its yearly Sharpe must not be over
the flag (canon B6: red, never a winner); its worst fold, out-of-sample, must pass (`lab.folds`);
and the desk's engine, run again on the same cell, must give the same trades (B2). Any one
failing leaves the line with no winner and says which, in words, never a quiet default.

THE GENERIC KIND (LAD-03, STR-20). Beside the ticker-specific winners, one setting of a rule is
judged on all its lines pooled (`lab.basket.pool`): one surface, one Sharpe for the rule over its
universe, through the very same tests. It is labelled `generic`, the others `ticker-specific`, and
it is generic only if no one line carries it: the pool of the other lines, without the line it
earns most on, must still pass the first rung (LEAST_LINES lines in all). A setting that earns on
one line of forty is ticker-specific however the pool reads; one that earns a little on each is
generic. The winner names the lines it was pooled over (`Winner.lines`).

`laid` reads a finished pass back (`lab.trawl`) from its journals, every cell that failed or
never ran named. `against_holding` refuses a winner Hansen's test does not find better than
holding its line. `write` puts the board in `trawl-winners.json` for the ladder: every winner,
ticker-specific and `generic` apart, with its figures, and every line refused with its reason.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import asdict, dataclass, field, replace
from datetime import date, timedelta
from decimal import Decimal, localcontext
from pathlib import Path
from typing import TYPE_CHECKING, Any

from desk import orders
from desk.lines import Line
from desk.store import Bar
from desk.strategy import ARITHMETIC
from lab import batch, cell, deflated, luck, plateau, rung, shuffled_search, variants
from lab import verdict as five
from lab.cell import Cell, Key, Record
from lab.folds import Walked
from lab.plateau import Grid, Setting
from lab.rung import Answer, Verdict
from lab.spec import Spec

if TYPE_CHECKING:
    from lab.reproduce import Reproduction

Walk = Callable[[Verdict], Walked[Verdict]]  #: a setting's folds, the in-sample before each
Rerun = Callable[[Verdict], Verdict]  #: the same cell on the desk's engine
Judge = Callable[[Record], Verdict]  #: a kept record judged by the first rung, after costs
Outcomes = Mapping[tuple[str, ...], dict[str, Any]]  #: a journal's last outcome by cell
Holding = Callable[[Line], Sequence[tuple[date, float]]]  #: a line's closes in pounds

TICKER = "ticker-specific"  #: a winner of one line's own surface
GENERIC = "generic"  #: a winner of the rule's lines pooled
ALL = "ALL"  #: the line of a generic row: every line of the rule, pooled
LEAST_LINES = 2  #: the lines a generic setting is pooled over, at least


@dataclass(frozen=True)
class Winner:
    """A line's winner for a row: its setting and the figures that earned it."""

    line: str
    row: str
    rule: str  #: the setting's own strategy name
    setting: tuple[str, ...]
    depth: int  #: steps inside its plateau
    trials: int  #: every trial of the row's family, the count it was corrected for
    chance: float  #: the deflated Sharpe's chance of beating luck's best
    yearly: float  #: the yearly Sharpe, never over the flag
    worst_in: str | None  #: the worst fold's in-sample t
    worst_out: str | None  #: the worst fold's out-of-sample t
    kind: str = TICKER
    lines: int = 1  #: the lines its verdict is pooled over: one for a ticker's own winner
    shuffled: str = ""  #: the share of searches on shuffled history as good (information only)


@dataclass(frozen=True)
class Refused:
    """A line with no winner for a row, and the reason in words."""

    line: str
    row: str
    reason: str
    kind: str = TICKER


@dataclass(frozen=True)
class Surfaces:
    """A finished pass read back: each row's surface on each line, and every cell not on one."""

    tried: Mapping[tuple[str, str], Mapping[Setting, Verdict]]  #: by row and line
    failed: tuple[str, ...]  #: each cell that failed or never ran, with why


def outcomes(journal: Path) -> Outcomes:
    """A line's journal read once: each cell's last outcome, a record or its failure, by cell."""
    return {tuple(row["cell"]): row for row in batch.rows(journal)}


def laid(
    read: Callable[[Line], Outcomes],
    cells: Mapping[Line, Sequence[Cell]],
    book: Mapping[str, Spec],
    judge: Judge,
) -> Surfaces:
    """Each line's outcomes (`outcomes`) for its cells: a record judged and laid on its row's
    surface on its line at its setting; a failure, a cell never run and a cell kept under other
    code than `cell.LOADED` are named, never judged."""
    named = {
        v.spec.name: (spec.name, v.setting)
        for spec in book.values()
        for v in (variants.variants(spec) if spec.ranges else (variants.Variant((), spec),))
    }
    tried: dict[tuple[str, str], dict[Setting, Verdict]] = {}
    failed: list[str] = []
    for line, made in cells.items():
        last = read(line)
        on = f"{line.symbol}.{line.venue}"
        for todo in made:
            base, _, stop = todo.strategy.partition("|")  #: a stop's cells are its own surface
            row, setting = named[base]
            surface = f"{row}|{stop}" if stop else row
            found = last.get(tuple(batch.row(todo)), {"error": "never ran"})
            if "error" not in found and found["code"] != cell.LOADED:
                found = {"error": f"kept under other code {found['code']}"}
            if "error" in found:
                failed.append(f"{todo.strategy} on {on}: {found['error']}")
                continue
            kept_as = batch.record(todo, found)
            tried.setdefault((surface, on), {})[setting] = judge(kept_as)
    return Surfaces(tried, tuple(failed))


def judge(
    row: str, grid: Grid, tried: Mapping[Setting, Verdict], trials: int, walk: Walk, rerun: Rerun
) -> Winner | Refused:
    """One line's winner for a row: its plateau's centre if every test holds, else why not.

    Every setting tried is a trial, so a family count below the settings in hand is refused.
    """
    centre = plateau.choose(grid, tried)
    cell_line = centre.verdict.key.cell.line
    on = f"{cell_line.symbol}.{cell_line.venue}"
    return _judged(row, on, centre, len(tried), trials, walk, rerun, TICKER)


def generic_pooled(row: str, grid: Grid, pool: Pool, trials: int, rerun: Rerun) -> Winner | Refused:
    """The rule's one generic setting: its lines pooled setting by setting (`Pool`), the centre of
    the pooled surface judged by the ladder's own five-check years and luck (`_pooled`) on its
    running figures, refused as ticker-specific unless it passes by itself on LEAST_LINES lines
    without its carrier (`Pool.carried`): no line's trades are ever held beside another's."""
    if len(pool.lines) < LEAST_LINES:
        raise ValueError(f"row {row}: {len(pool.lines)} lines pooled, {LEAST_LINES} or more")
    pooled = pool.pooled()
    centre = plateau.choose(grid, pooled)
    out = _pooled(row, centre, pool.figures(centre.setting), len(pooled), trials, rerun)
    if not isinstance(out, Winner):
        return out
    carrier, rest = pool.carried(centre.setting)
    if not rest.passed:
        return Refused(ALL, row, f"ticker-specific: carried by {carrier}", GENERIC)
    return replace(out, lines=len(pool.lines))


Again = Callable[
    [Line, Collection[Setting]], Mapping[Setting, Verdict]
]  #: a line's verdicts read back


@dataclass
class Figures:
    """One setting's lines pooled so far, in figures that never grow with them: its window, its
    trades counted, their gains summed in the order `basket.pool` sums them, its lowest stop."""

    key: Key  #: the first line's
    reproduced: tuple[Reproduction, ...]
    start: date  #: the window, its earliest line's start to its latest line's end
    end: date
    trades: int = 0
    total: Decimal = Decimal(0)
    squares: Decimal = Decimal(0)  #: the gains' squares summed, for the spread about their mean
    stop: Decimal | None = None  #: the one gain planted among them (`rung.planted`)
    shape: deflated.Totals = deflated.Totals()  #: the gains' running sums, for the luck test
    sold: dict[date, float] = field(default_factory=dict)  #: the book's pounds on each sale day
    bought: date | None = None  #: the first buy

    def add(self, verdict: Verdict) -> None:
        """A line's verdict at this setting, counted and let go."""
        made = verdict.key.cell
        self.start, self.end = min(self.start, made.start), max(self.end, made.end)
        with localcontext(ARITHMETIC):
            for trade in verdict.trades:
                self.trades, self.total = self.trades + 1, self.total + trade.gain
                self.squares += trade.gain**2
                self.shape = self.shape.add(float(trade.gain))
                sale = trade.held[1]
                self.sold[sale] = self.sold.get(sale, 0.0) + float(trade.gross - trade.costs.total)
                self.bought = min(trade.held[0], self.bought or trade.held[0])
                if trade.stopped is not None:
                    self.stop = (
                        trade.stopped if self.stop is None else min(self.stop, trade.stopped)
                    )

    def gains(self) -> tuple[int, Decimal]:
        """The gains counted and their mean, the planted one last, as `rung.mean_and_error`."""
        with localcontext(ARITHMETIC):
            if self.stop is None:
                return self.trades, self.total / max(self.trades, 1)
            return self.trades + 1, (self.total + self.stop) / (self.trades + 1)

    def days(self) -> list[tuple[date, float]]:
        """The pooled book's pounds after costs on each weekday, from its first buy to its last
        sale: the dated gains the five checks read (a day with no sale is a day of nothing)."""
        if self.bought is None:
            raise ValueError("a book of no trades has no days")
        sold, first = self.sold, self.bought
        days = (first + timedelta(n) for n in range((max(sold) - first).days + 1))
        return [(day, sold.get(day, 0.0)) for day in days if day.weekday() < 5 or day in sold]

    def verdict(self, spread: Decimal) -> Verdict:
        """The pooled verdict with its trades let go: its t from the squared gaps to the mean."""
        n, mean = self.gains()
        t = None
        with localcontext(ARITHMETIC):
            if self.trades > 1:
                if not spread:
                    raise ValueError(f"{n} gains all of {mean}: no spread to judge them by")
                t = mean / (spread / (n - 1) / n).sqrt()
        first = self.key.cell
        window = Cell(first.strategy, first.line, self.start, self.end, span=first.span)
        key = replace(self.key, cell=window)
        return Verdict(key, orders.BROKER, (), t, rung.decide(self.trades, t), self.reproduced)


class Pool:
    """A row's one stop, its lines pooled setting by setting as each is judged: a line's
    verdicts are counted into each setting's `Figures` and let go, and the line keeps only its
    place in the journal (`again`, read back only for the carrier of a setting)."""

    def __init__(self, again: Again) -> None:
        self.lines: list[Line] = []
        self._again = again
        self._figures: dict[Setting, Figures] = {}

    def add(self, line: Line, surface: Mapping[Setting, Verdict]) -> None:
        """Pool a line's whole surface; the caller then lets it go."""
        self.lines.append(line)
        for setting, verdict in surface.items():
            made = verdict.key.cell
            first = Figures(verdict.key, verdict.reproduced, made.start, made.end)
            self._figures.setdefault(setting, first).add(verdict)

    def pooled(self) -> dict[Setting, Verdict]:
        """Each setting's lines pooled (`basket.pool`), its trades let go, once, at the end: the
        spread about each mean from the running sums of gains and their squares, no line re-read."""
        out: dict[Setting, Verdict] = {}
        with localcontext(ARITHMETIC):
            for s, f in self._figures.items():
                mean = f.gains()[1]
                spread = f.squares - 2 * mean * f.total + f.trades * mean**2
                if f.stop is not None:  #: the planted gain, last, as `rung.planted` puts it
                    spread += (f.stop - mean) ** 2
                out[s] = f.verdict(spread)
        return out

    def figures(self, setting: Setting) -> Figures:
        """One setting's running figures, as the luck and years checks read them."""
        return self._figures[setting]

    def carried(self, setting: Setting) -> tuple[str, Verdict]:
        """The line of highest t at one setting, the rest pooled, read back a line at a time."""
        ts = [(self._again(n, (setting,))[setting].t, n) for n in self.lines]
        top = max(ts, key=lambda p: (p[0] is not None, p[0] or 0))[1]
        rest = Pool(self._again)
        for line in (n for n in self.lines if n is not top):
            rest.add(line, {setting: self._again(line, (setting,))[setting]})
        return f"{top.symbol}.{top.venue}", rest.pooled()[setting]


def _pooled(
    row: str, centre: plateau.Chosen, book: Figures, settings: int, trials: int, rerun: Rerun
) -> Winner | Refused:
    """The pooled centre of a generic row, asked what the ladder asks of any book: its luck, at
    the whole family's trial count, and its years, never a plateau or a fold of its own."""
    if trials < settings:
        raise ValueError(f"row {row}: {trials} trials for {settings} settings tried")
    verdict = centre.verdict
    flag = yearly(verdict, book)
    if flag is None or flag > five.SHARPE_STOP or not book.trades:
        return Refused(ALL, row, f"yearly Sharpe {flag}, over the flag or none", GENERIC)
    gains = book.days()
    said = {"luck": five.luck_answer(gains, trials), "years": five.years_answer(gains)}
    if any(answer is not Answer.PASS for answer in said.values()):
        return Refused(ALL, row, f"not believed on the five checks: {_named(said)}", GENERIC)
    again = rerun(verdict)  #: pooled as `Pool` pools, its trades let go: its t and answer
    if (again.answer, again.t) != (verdict.answer, verdict.t):
        return Refused(ALL, row, "the desk's engine, run again, gives other trades", GENERIC)
    return Winner(
        ALL, row, verdict.key.cell.strategy, tuple(map(str, centre.setting)), centre.depth,
        trials, chance(verdict, book, trials), flag, None, None, GENERIC,
    )  # fmt: skip


def chance(verdict: Verdict, book: Figures, trials: int) -> float:
    """The deflated Sharpe's chance of a pooled verdict, from its running figures alone: as
    `deflated.read` takes it from every gain, the planted one among them."""
    n, _ = book.gains()
    total = book.shape if book.stop is None else book.shape.add(float(book.stop))
    sharpe = deflated.per_trade(float(verdict.t or 0), n)
    bar = deflated.best_by_luck(1 / (n - 1), trials)
    return deflated.deflate(sharpe, bar, n, *total.shape())


def yearly(verdict: Verdict, book: Figures) -> float | None:
    """The yearly Sharpe of a pooled verdict; nothing when it has no t."""
    if verdict.t is None:
        return None
    n, _ = book.gains()
    years = (verdict.key.cell.end - verdict.key.cell.start).days / 365.25  #: deflated's year
    return deflated.per_trade(float(verdict.t), n) * math.sqrt(n / years)


def _named(said: Mapping[str, Answer]) -> dict[str, str]:
    return {name: answer.name for name, answer in said.items()}


def _judged(
    row: str,
    line: str,
    centre: plateau.Chosen,
    settings: int,
    trials: int,
    walk: Walk,
    rerun: Rerun,
    kind: str,
) -> Winner | Refused:
    """The plateau's centre of one surface (chosen once by the caller), put through every test."""
    if trials < settings:
        raise ValueError(f"row {row}: {trials} trials for {settings} settings tried")
    verdict = centre.verdict
    if not centre.passed:
        return Refused(line, row, f"no plateau: the deepest setting is {centre.depth} deep", kind)
    one = deflated.read(luck.correct([verdict], trials - 1), None)[0]
    if one.least is not Answer.PASS or one.sharpe is None or one.yearly is None:
        said = _named(one.rungs)
        return Refused(line, row, f"not believed after costs: {said}", kind)
    walked = walk(verdict)
    worst = walked.worst
    if not walked.passed:
        return Refused(
            line, row, f"worst fold {worst.outside.answer.name}, t {worst.outside.t}", kind
        )
    again = rerun(verdict)
    if (again.trades, again.t) != (verdict.trades, verdict.t):
        return Refused(line, row, "the desk's engine, run again, gives other trades", kind)
    return Winner(
        line, row, verdict.key.cell.strategy, tuple(map(str, centre.setting)), centre.depth,
        trials, one.deflated, one.yearly, _t(worst.inside.t), _t(worst.outside.t), kind,
    )  # fmt: skip


def in_pounds(
    read: Callable[[Line], Sequence[Bar]], rates: rung.Rates, window: tuple[date, date], line: Line
) -> list[tuple[date, float]]:
    """A line's closes in the window, each in pounds at its own day's rate (B4)."""
    shown = (b for b in read(line) if window[0] <= b.day <= window[1])
    return [(b.day, float(b.close * rung.rate(line, rates, b.day))) for b in shown]


def against_holding(
    one: Winner | Refused,
    tried: Mapping[str, Mapping[Setting, Verdict]],
    line: Line,
    holding: Holding,
) -> Winner | Refused:
    """A winner stays only if Hansen's test finds the best of all the settings it was picked
    from better than holding its line over the same days, a trade's gain on the day it sold."""
    if not isinstance(one, Winner):
        return one
    family = [verdict for stop in tried.values() for verdict in stop.values()]
    window, closes = family[0].key.cell, holding(line)
    pairs = zip(closes, closes[1:], strict=False)
    held = {d: now / was - 1 for (_, was), (d, now) in pairs if window.start <= d <= window.end}
    gains = []
    for verdict in family:
        sold = dict.fromkeys(held, 0.0)
        for trade in verdict.trades:
            sold[trade.held[1]] += float(trade.gain)  # a sale on no held day is a named FAULT
        gains.append(list(sold.values()))
    p = shuffled_search.superior(gains, list(held.values()), f"{one.row} {one.line}")
    if p <= shuffled_search.SPA_P:
        return one
    why = f"not better than holding by Hansen's test: p {p:.3f}, won {one.setting}"
    return Refused(one.line, one.row, why)


def write(path: Path, board: list[Winner | Refused]) -> None:
    """The board as the ladder reads it: `winners` and `refused`, each line once, and the `code`
    (`cell.LOADED`) that made it."""
    lines = [f"{one.line}/{one.row}" for one in board]
    doubled = sorted(pair for pair, times in Counter(lines).items() if times > 1)
    if doubled:
        raise ValueError(f"a line and row twice on one board: {doubled}")
    won = [one for one in board if isinstance(one, Winner)]
    winners = [asdict(one) for one in won if one.kind == TICKER]  #: the ladder takes these up
    pooled = [asdict(one) for one in won if one.kind == GENERIC]  #: a line of no store: kept apart
    refused = [asdict(one) for one in board if not isinstance(one, Winner)]
    rows = {"code": cell.LOADED, "winners": winners, "generic": pooled, "refused": refused}
    path.write_text(json.dumps(rows, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _t(t: Decimal | None) -> str | None:
    return None if t is None else str(t)
