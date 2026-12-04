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
it is generic only if the setting passes the first rung on at least LEAST_LINES lines: a setting
that wins on one line only is ticker-specific, however well the pool reads.

`write` puts the board in `trawl-winners.json` for the ladder: every winner with its setting,
depth, trial count, deflated chance, yearly Sharpe and its worst fold's in-sample and
out-of-sample t side by side, and every line refused with its reason.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from decimal import Decimal
from pathlib import Path

from lab import basket, deflated, luck, plateau
from lab.folds import Walked
from lab.plateau import Grid, Setting
from lab.rung import Answer, Verdict

Walk = Callable[[Verdict], Walked[Verdict]]  #: a setting's folds, the in-sample before each
Rerun = Callable[[Verdict], Verdict]  #: the same cell on the desk's engine

TICKER = "ticker-specific"  #: a winner of one line's own surface
GENERIC = "generic"  #: a winner of the rule's lines pooled
ALL = "ALL"  #: the line of a generic row: every line of the rule, pooled
LEAST_LINES = 2  #: the lines a generic setting must win on, each by itself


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


@dataclass(frozen=True)
class Refused:
    """A line with no winner for a row, and the reason in words."""

    line: str
    row: str
    reason: str
    kind: str = TICKER


def judge(
    row: str, grid: Grid, tried: Mapping[Setting, Verdict], trials: int, walk: Walk, rerun: Rerun
) -> Winner | Refused:
    """One line's winner for a row: its plateau's centre if every test holds, else why not.

    Every setting tried is a trial, so a family count below the settings in hand is refused.
    """
    if trials < len(tried):
        raise ValueError(f"row {row}: {trials} trials for {len(tried)} settings tried")
    verdict = plateau.choose(grid, tried).verdict
    line = f"{verdict.key.cell.line.symbol}.{verdict.key.cell.line.venue}"
    return _judged(row, line, grid, tried, trials, walk, rerun, TICKER)


def generic(
    row: str,
    grid: Grid,
    by_line: Mapping[str, Mapping[Setting, Verdict]],
    trials: int,
    walk: Walk,
    rerun: Rerun,
) -> Winner | Refused:
    """The rule's one generic setting: its lines pooled setting by setting and judged as one
    surface, refused as ticker-specific unless it passes by itself on LEAST_LINES lines."""
    if len(by_line) < LEAST_LINES:
        raise ValueError(f"row {row}: {len(by_line)} lines pooled, {LEAST_LINES} or more")
    named = sorted(by_line)
    settings = {s for tried in by_line.values() for s in tried}
    pooled = {s: basket.pool([by_line[n][s] for n in named if s in by_line[n]]) for s in settings}
    out = _judged(row, ALL, grid, pooled, trials, walk, rerun, GENERIC)
    if not isinstance(out, Winner):
        return out
    wins = [
        n
        for n in named
        if any(tuple(map(str, s)) == out.setting and v.passed for s, v in by_line[n].items())
    ]
    if len(wins) < LEAST_LINES:
        return Refused(ALL, row, f"ticker-specific: wins on {wins or 'no line'} only", GENERIC)
    return out


def _judged(
    row: str,
    line: str,
    grid: Grid,
    tried: Mapping[Setting, Verdict],
    trials: int,
    walk: Walk,
    rerun: Rerun,
    kind: str,
) -> Winner | Refused:
    """The plateau's centre of one surface, put through every test after costs."""
    centre = plateau.choose(grid, tried)
    verdict = centre.verdict
    if not centre.passed:
        return Refused(line, row, f"no plateau: the deepest setting is {centre.depth} deep", kind)
    one = deflated.read(luck.correct([verdict], trials - 1), None)[0]
    if one.least is not Answer.PASS or one.sharpe is None or one.yearly is None:
        said = {name: answer.name for name, answer in one.rungs.items()}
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
    """The board as the ladder reads it: `winners` and `refused`, each line once."""
    lines = [f"{one.line}/{one.row}" for one in board]
    if len(set(lines)) != len(lines):
        raise ValueError(f"a line and row twice on one board: {sorted(lines)[:3]}...")
    rows: dict[str, list[dict[str, object]]] = {"winners": [], "refused": []}
    for one in board:
        rows["winners" if isinstance(one, Winner) else "refused"].append(asdict(one))
    path.write_text(json.dumps(rows, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _t(t: Decimal | None) -> str | None:
    return None if t is None else str(t)
