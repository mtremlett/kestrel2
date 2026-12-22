"""judge_board_crash - THE CRASH RUNG ASKED OF A STRATEGY'S OWN HOLDINGS on the board.

The strategy's daily account, at the full size it trades, is taken through each crash the desk
named before any result (`stress.EPISODES`) and read by the crash rung. A crash that begins before
the strategy's own warm-up is over (`warm`), or that the sessions do not hold whole, is
untested: never survived, and said in the row."""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from datetime import date

import numpy as np
from numpy.typing import NDArray

from lab import judge, judge_book, judge_crash, judge_rung_crash, judge_strategies, stress
from lab.judge_rung import Rung
from lab.worlds import World

#: sessions before the first holding decided on a whole look-back, the longest of the board's four
WARM = 1 + max(
    *judge_strategies.BLEND,
    judge_strategies.DUAL,
    judge_strategies.AVERAGE,
    *judge_strategies.RANK,
)


def _no_world(world: World, marks: dict[str, float]) -> bool:
    """The rung is proved on planted accounts (`proved`), never asked of a planted world."""
    raise NotImplementedError("crash: proved on its planted accounts, not on a world")


BOARD_CRASH = Rung("crash", (("limit", judge_rung_crash.MOST_COST),), _no_world)


def proved(marks: tuple[tuple[str, float], ...]) -> bool:
    """Whether the marks are the column's and each planted account is given its frozen answer."""
    frozen, answers = judge_rung_crash.sided().column
    return marks == frozen and all(
        judge_rung_crash.passes(kind, range(a.markets), 1.0) == (a.markets if a.passes else 0)
        for kind, a in answers.items()
    )


def named(days: tuple[date, ...], warm: int = WARM) -> list[judge_crash.Crash]:
    """Each named crash as a span of the sessions; one not traded through whole, begun before the
    strategy's `warm` sessions are over, is put at the first day, before any trading, so the rung
    reads it as untested."""
    out = []
    for e in stress.EPISODES:
        first, last = bisect_left(days, e.first), bisect_right(days, e.last) - 1
        whole = warm <= first <= last and days[-1] >= e.last
        out.append(judge_crash.Crash(e.name, first if whole else 0, last if whole else 0))
    return out


def stands(
    held: NDArray[np.int64],
    closes: NDArray[np.int64],
    days: tuple[date, ...],
    warm: int = WARM,
) -> bool:
    """Whether the holdings survived every named crash."""
    book = judge_book.run(closes, held, judge.CAPITAL, judge_book.Costs())
    got = judge_rung_crash.read(book, judge.CAPITAL, named(days, warm))
    return got is judge_rung_crash.Verdict.SURVIVED


def said(days: tuple[date, ...], warm: int = WARM) -> str:
    """The row's words for the named crashes these sessions cannot test."""
    left = [c.name for c in named(days, warm) if c.first == 0]
    return f"; crashes untested: {', '.join(left)}" if left else ""
