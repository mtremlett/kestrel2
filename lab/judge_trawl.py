"""judge_trawl - each single-line winner of the trawl's board put to the new ladder
(`judge_final.answer`), its luck bar raised by that winner's own count of tries. The old ladder
is not asked. The winner's book is handed in: reading it from stored prices is the next step."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from lab import judge_crash, judge_final, judge_tries
from lab.judge_planted import PlantedMarket
from lab.ladder_set_trawl import winners
from lab.trawl_board import Winner

SURVIVAL_DRAW = (
    0  #: the one seed of the survival rung's redrawn histories, so a rerun answers alike
)

#: a winner -> its daily book and the named crashes it is read against
BookOf = Callable[[Winner], tuple[PlantedMarket, list[judge_crash.Crash]]]


class Judged(NamedTuple):
    """One winner's answer: its line and row, the luck mark it was asked at, and the answer."""

    line: str
    row: str
    mark: float
    final: judge_final.Final


def judged(home: Path, book_of: BookOf) -> list[Judged]:
    """Every winner on the board in `home`, judged at the mark its own tries set."""
    out = []
    for won in winners(home):
        strategy, crashes = book_of(won)
        final = judge_final.answer(strategy, crashes, SURVIVAL_DRAW, won.trials)
        out.append(Judged(won.line, won.row, judge_tries.mark(won.trials), final))
    return out
