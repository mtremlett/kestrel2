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

`laid` reads a finished pass back (`lab.trawl`): each row's surface on each line from the
pass's journals, each read once for all its rows (`laid`), every cell that failed or never ran
named, never a quiet hole.

`write` puts the board in `trawl-winners.json` for the ladder: every ticker winner (the pooled
`generic` winners beside them, a line the ladder's store does not hold) with its setting,
depth, trial count, deflated chance, yearly Sharpe and its worst fold's in-sample and
out-of-sample t side by side, and every line refused with its reason.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from desk.lines import Line
from lab import basket, batch, cell, deflated, luck, plateau, variants
from lab import verdict as five
from lab.cell import Cell, Record
from lab.folds import Walked
from lab.plateau import Grid, Setting
from lab.rung import Answer, Priced, Verdict
from lab.spec import Spec

Walk = Callable[[Verdict], Walked[Verdict]]  #: a setting's folds, the in-sample before each
Rerun = Callable[[Verdict], Verdict]  #: the same cell on the desk's engine
Judge = Callable[[Record], Verdict]  #: a kept record judged by the first rung, after costs
Outcomes = Mapping[tuple[str, ...], dict[str, Any]]  #: a journal's last outcome by cell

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
    return _judged(
        row,
        f"{cell_line.symbol}.{cell_line.venue}",
        centre,
        len(tried),
        trials,
        walk,
        rerun,
        TICKER,
    )


def generic(
    row: str,
    grid: Grid,
    by_line: Mapping[str, Mapping[Setting, Verdict]],
    trials: int,
    rerun: Rerun,
) -> Winner | Refused:
    """The rule's one generic setting from every line's whole surface (`generic_pooled`)."""
    named = sorted(by_line)
    settings = {s for tried in by_line.values() for s in tried}
    pooled = {s: basket.pool([by_line[n][s] for n in named if s in by_line[n]]) for s in settings}

    def at(setting: Setting) -> dict[str, Verdict]:
        return {n: v for n in named for s, v in by_line[n].items() if s == setting}

    return generic_pooled(row, grid, pooled, len(by_line), at, trials, rerun)


def generic_pooled(
    row: str,
    grid: Grid,
    pooled: Mapping[Setting, Verdict],
    lines: int,
    at: Callable[[Setting], Mapping[str, Verdict]],
    trials: int,
    rerun: Rerun,
) -> Winner | Refused:
    """The rule's one generic setting: its lines pooled setting by setting (`Pool`), the centre of
    the pooled surface judged by the ladder's own five-check years and luck (`_pooled`), refused
    as ticker-specific unless it passes by itself on LEAST_LINES lines. Only the centre's own
    line by line verdicts are asked for, once (`at`: each line read again from its journal)."""
    if lines < LEAST_LINES:
        raise ValueError(f"row {row}: {lines} lines pooled, {LEAST_LINES} or more")
    centre = plateau.choose(grid, pooled)
    out = _pooled(row, centre, len(pooled), trials, rerun)
    if not isinstance(out, Winner):
        return out
    each = at(centre.setting)
    carrier = max(each, key=lambda n: (each[n].t is not None, each[n].t or 0))
    rest = [v for n, v in each.items() if n != carrier]
    if len(each) < LEAST_LINES or not basket.pool(rest).passed:
        return Refused(ALL, row, f"ticker-specific: carried by {carrier}", GENERIC)
    return replace(out, lines=len(each))


class Pool:
    """A row's one stop, its lines pooled setting by setting as each is judged: the line's
    verdicts are let go at once, each setting keeping only its trades (the pooled book) and a
    verdict stripped of them, and the line only its place in the journal (`again` reads it
    back, for the one setting that wins)."""

    def __init__(self, again: Callable[[Line, Setting], Verdict]) -> None:
        self.lines: list[Line] = []
        self._again = again
        self._thin: dict[Setting, list[Verdict]] = {}
        self._trades: dict[Setting, list[tuple[Priced, ...]]] = {}

    def add(self, line: Line, surface: Mapping[Setting, Verdict]) -> None:
        """Pool a line's whole surface; the caller then lets it go."""
        self.lines.append(line)
        for setting, verdict in surface.items():
            self._thin.setdefault(setting, []).append(replace(verdict, trades=()))
            self._trades.setdefault(setting, []).append(verdict.trades)

    def pooled(self) -> dict[Setting, Verdict]:
        """Each setting's lines pooled (`basket.pool`), once, at the end."""
        return {
            s: basket.pool([replace(t, trades=b) for t, b in zip(self._thin[s], book, strict=True)])
            for s, book in self._trades.items()
        }

    def at(self, setting: Setting) -> dict[str, Verdict]:
        """Each pooled line's own verdict at one setting, read back from its journal."""
        return {f"{n.symbol}.{n.venue}": self._again(n, setting) for n in self.lines}


def _book(trades: Sequence[Priced]) -> list[tuple[date, float]]:
    """A pooled book's pounds after costs on each weekday, from its first buy to its last sale:
    the dated gains the five checks read (a day with no sale is a day of nothing)."""
    sold: dict[date, float] = {}
    for trade in trades:
        sold[trade.held[1]] = sold.get(trade.held[1], 0.0) + float(trade.gross - trade.costs.total)
    first, last = min(t.held[0] for t in trades), max(sold)
    days = (first + timedelta(n) for n in range((last - first).days + 1))
    return [(day, sold.get(day, 0.0)) for day in days if day.weekday() < 5 or day in sold]


def _pooled(
    row: str, centre: plateau.Chosen, settings: int, trials: int, rerun: Rerun
) -> Winner | Refused:
    """The pooled centre of a generic row, asked what the ladder asks of any book: its luck, at
    the whole family's trial count, and its years, never a plateau or a fold of its own."""
    if trials < settings:
        raise ValueError(f"row {row}: {trials} trials for {settings} settings tried")
    verdict = centre.verdict
    one = deflated.read(luck.correct([verdict], trials - 1), None)[0]
    if one.yearly is None or one.yearly > five.SHARPE_STOP or not verdict.trades:
        return Refused(ALL, row, f"yearly Sharpe {one.yearly}, over the flag or none", GENERIC)
    gains = _book(verdict.trades)
    said = {"luck": five.luck_answer(gains, trials), "years": five.years_answer(gains)}
    if any(answer is not Answer.PASS for answer in said.values()):
        return Refused(ALL, row, f"not believed on the five checks: {_named(said)}", GENERIC)
    again = rerun(verdict)
    if (again.trades, again.t) != (verdict.trades, verdict.t):
        return Refused(ALL, row, "the desk's engine, run again, gives other trades", GENERIC)
    return Winner(
        ALL, row, verdict.key.cell.strategy, tuple(map(str, centre.setting)), centre.depth,
        trials, one.deflated, one.yearly, None, None, GENERIC,
    )  # fmt: skip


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
