"""kill_board - THE FALL LINE a paper strategy dies at, written from its own backtest."""

from __future__ import annotations

import statistics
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


TURNOVER_TIMES = 2.0


@dataclass(frozen=True)
class TurnoverLine:
    """The turnover line written: a year's trading that kills, the backtest's own, the day."""

    turnover: float
    backtest_turnover: float
    written: date


def turnover_written(backtest_turnover: float, on: date) -> TurnoverLine:
    """The turnover line from a backtest's yearly share of account traded; zero is refused."""
    if backtest_turnover <= 0:
        raise ValueError("backtest never traded: a line of nothing would stop every strategy")
    return TurnoverLine(TURNOVER_TIMES * backtest_turnover, backtest_turnover, on)


def turnover_broken(line: TurnoverLine, paper_turnover: float) -> str:
    """Empty while paper trades within the line a year, else the words naming it broken."""
    if paper_turnover <= line.turnover:
        return ""
    return (
        f"broken: paper traded {paper_turnover:.1f} times its account a year, past the line "
        f"{line.turnover:.1f} written {line.written} (backtest's {line.backtest_turnover:.1f})"
    )


COST_TIMES = 1.25


@dataclass(frozen=True)
class CostLine:
    """The cost line written: a trade's cost that kills, the backtest's own average, the day."""

    cost: float
    backtest_cost: float
    written: date


def cost_written(backtest: Sequence[float], on: date) -> CostLine:
    """The cost line from each backtest trade's cost share; a backtest paying nothing is refused."""
    average = sum(backtest) / len(backtest) if backtest else 0.0
    if average <= 0:
        raise ValueError("backtest paid no cost: a line of nothing would stop every strategy")
    return CostLine(COST_TIMES * average, average, on)


def cost_broken(line: CostLine, paper: Sequence[float]) -> str:
    """Empty with no trade or an average within the line, else the words naming it broken."""
    if not paper:
        return ""
    average = sum(paper) / len(paper)
    if average <= line.cost:
        return ""
    return (
        f"broken: paper paid {average:.2%} a trade, past the line {line.cost:.2%} written "
        f"{line.written} (backtest's {line.backtest_cost:.2%})"
    )


MIN_INDEX_DAYS = 5


@dataclass(frozen=True)
class IndexLine:
    """The index line written: the correlation that kills, the backtest's own, the day."""

    correlation: float
    backtest_correlation: float
    written: date


def _correlation(own: Sequence[float], index: Sequence[float]) -> float | None:
    """Correlation of paired daily moves; None when too short or either side is flat.

    Raises ValueError when the two series differ in length: misaligned days are a data fault.
    """
    if len(own) != len(index):
        raise ValueError(f"series of different length: {len(own)} days against {len(index)}")
    if len(own) < 2:
        return None
    if len(set(own)) < 2 or len(set(index)) < 2:
        return None
    return statistics.correlation(own, index)


def index_written(backtest: Sequence[float], index: Sequence[float], on: date) -> IndexLine:
    """The index line, halfway from the backtest's correlation up to one; a flat one is refused."""
    found = _correlation(backtest, index)
    if found is None:
        raise ValueError("backtest too flat to give a correlation with the index")
    return IndexLine(found + (1 - found) / 2, found, on)


def index_broken(line: IndexLine, paper: Sequence[float], index: Sequence[float]) -> str:
    """Empty with too few days or a correlation within the line, else the words naming it."""
    found = _correlation(paper, index)
    if found is None or len(paper) < MIN_INDEX_DAYS or found <= line.correlation:
        return ""
    return (
        f"broken: paper moved {found:.2f} with the index, past the line {line.correlation:.2f} "
        f"written {line.written} (backtest's {line.backtest_correlation:.2f})"
    )
