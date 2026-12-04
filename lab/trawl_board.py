"""trawl_board - THE BOARD, TICKER BY TICKER: of one row's settings tried on one line, the one
winner the ladder takes up, or the reason there is none (BT-10, LAD-04, LAD-08, BT-08, B2).

A row's cells on a line are a surface (`lab.plateau`): the winner is the centre of its plateau,
never the best score, and a lone peak is refused however high it stands. The centre is then
judged as the ladder judges anything, after costs: its deflated Sharpe, from the trial count of
the row's whole family (`lab.deflated`), must be believed; its yearly Sharpe must not be over
the flag (canon B6: red, never a winner); its worst fold, out-of-sample, must pass (`lab.folds`);
and the desk's engine, run again on the same cell, must give the same trades (B2). Any one
failing leaves the line with no winner and says which, in words, never a quiet default.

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

from lab import deflated, luck, plateau
from lab.folds import Walked
from lab.plateau import Grid, Setting
from lab.rung import Answer, Verdict

Walk = Callable[[Verdict], Walked[Verdict]]  #: a setting's folds, the in-sample before each
Rerun = Callable[[Verdict], Verdict]  #: the same cell on the desk's engine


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


@dataclass(frozen=True)
class Refused:
    """A line with no winner for a row, and the reason in words."""

    line: str
    row: str
    reason: str


def judge(
    row: str, grid: Grid, tried: Mapping[Setting, Verdict], trials: int, walk: Walk, rerun: Rerun
) -> Winner | Refused:
    """One line's winner for a row: its plateau's centre if every test holds, else why not.

    Every setting tried is a trial, so a family count below the settings in hand is refused.
    """
    if trials < len(tried):
        raise ValueError(f"row {row}: {trials} trials for {len(tried)} settings tried")
    centre = plateau.choose(grid, tried)
    verdict = centre.verdict
    line = f"{verdict.key.cell.line.symbol}.{verdict.key.cell.line.venue}"
    if not centre.passed:
        return Refused(line, row, f"no plateau: the deepest setting is {centre.depth} deep")
    one = deflated.read(luck.correct([verdict], trials - 1), None)[0]
    if one.least is not Answer.PASS or one.sharpe is None or one.yearly is None:
        said = {name: answer.name for name, answer in one.rungs.items()}
        return Refused(line, row, f"not believed after costs: {said}")
    walked = walk(verdict)
    worst = walked.worst
    if not walked.passed:
        return Refused(line, row, f"worst fold {worst.outside.answer.name}, t {worst.outside.t}")
    again = rerun(verdict)
    if (again.trades, again.t) != (verdict.trades, verdict.t):
        return Refused(line, row, "the desk's engine, run again, gives other trades")
    return Winner(
        line, row, verdict.key.cell.strategy, tuple(map(str, centre.setting)), centre.depth,
        trials, one.deflated, one.yearly, _t(worst.inside.t), _t(worst.outside.t),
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
