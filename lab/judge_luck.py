"""judge_luck - HOW FAR THE MEAN DAY STANDS ABOVE CASH, over its honest error, from the daily book.

The figure is the mean daily gain above the cash rate divided by its error. The error is the plain
one widened for days that move together (a Newey-West sum of the day-to-day echoes)
and never narrowed: days that swing against each other leave it as the plain error. Swings scaled
alike give the same figure. It sees the book and nothing else of the desk. The mark, the answers and
the pass or refusal are another card's."""

from __future__ import annotations

from dataclasses import dataclass
from math import floor, sqrt

import numpy as np
from numpy.typing import NDArray

from lab import judge_book

DAYS_A_YEAR = 252  #: trading days that make one year of a book
FEWEST_TRADES = 2  #: a book holding fewer trades has nothing to judge


@dataclass(frozen=True)
class Read:
    """The figure, and the years a book of this figure would need to reach `mark` (the figure
    grows as the root of the years; infinite when the mean day is not above cash)."""

    figure: float
    years: float


@dataclass(frozen=True)
class Nothing:
    """A book with nothing to judge, and why."""

    why: str


def _widening(spread: NDArray[np.float64]) -> float:
    """How much the variance of the mean is widened for days that move together: one plus twice the
    Bartlett-weighted echoes of each day in the days after it, never under one."""
    n = len(spread)
    lags = min(n - 1, floor(4 * (n / 100) ** (2 / 9)))
    own = float(spread @ spread) / n
    echoes = sum(
        (1 - k / (lags + 1)) * float(spread[k:] @ spread[:-k]) / n / own for k in range(1, lags + 1)
    )
    return float(max(1.0, 1 + 2 * echoes))


def stand(x: NDArray[np.float64]) -> float:
    """Widened errors the mean of `x` (three days or more that move) stands from nothing."""
    spread = x - x.mean()
    return float(x.mean()) / sqrt(float(spread @ spread) / len(x) * _widening(spread) / len(x))


def read(book: judge_book.Book, cash: float, trades: int, mark: float) -> Read | Nothing:
    """The book's mean daily return above `cash` (a daily rate) over its widened error, and the
    years to reach `mark`; `Nothing` when it holds under two trades, or its days do not move."""
    if trades < FEWEST_TRADES:
        return Nothing(f"{trades} trades held, under {FEWEST_TRADES}")
    excess = book.returns - cash
    if len(excess) < 3:
        return Nothing(f"{len(excess)} days, under 3")
    if np.ptp(excess) <= 1e-12 * float(np.abs(excess).max()):
        return Nothing("days that do not move")
    figure = stand(excess)
    years = len(excess) / DAYS_A_YEAR * (mark / figure) ** 2 if figure > 0 else float("inf")
    return Read(figure, years)
