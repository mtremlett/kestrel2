"""kill_board - THE FALL LINE a paper strategy dies at, written from its own backtest."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

LINE_TIMES = 1.5


@dataclass(frozen=True)
class Deaths:
    """The line written: the fall that kills, the backtest's own deepest fall, the day written."""

    fall: float
    backtest_fall: float
    written: date


def deepest_fall(account: Sequence[float]) -> float:
    """The deepest fall from a running high, as a share of that high."""
    high = 0.0
    worst = 0.0
    for value in account:
        high = max(high, value)
        if high > 0:
            worst = max(worst, 1 - value / high)
    return worst


def written(backtest: Sequence[float], on: date) -> Deaths:
    """The fall line from a backtest's closes; a backtest that never fell is refused."""
    worst = deepest_fall(backtest)
    if worst <= 0:
        raise ValueError("backtest never fell: a line of nothing would stop every strategy")
    return Deaths(LINE_TIMES * worst, worst, on)


def broken(deaths: Deaths, paper: Sequence[float]) -> str:
    """Empty while the paper record's fall is within the line, else the words naming it broken."""
    fall = deepest_fall(paper)
    if fall <= deaths.fall:
        return ""
    return (
        f"broken: paper fell {fall:.1%}, past the line {deaths.fall:.1%} written "
        f"{deaths.written} (backtest's deepest {deaths.backtest_fall:.1%})"
    )
