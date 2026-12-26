"""How a result reads without its best fund and without its best year (RB-791).

Told beside an answer, never a vote: no pass mark, rung or door moves.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from lab.judge_luck import DAYS_A_YEAR


@dataclass(frozen=True)
class Leans:
    """A yearly gain over swing for the whole and without its best fund and year."""

    whole: float
    without_best_fund: float
    without_best_year: float
    best_fund: str
    best_year: int


def _yearly(days: NDArray[np.float64]) -> float:
    """Yearly gain over swing of daily gains; zero swing or no days tells nothing."""
    swing = float(days.std(ddof=1)) if days.size > 1 else 0.0
    return float(days.mean()) / swing * DAYS_A_YEAR**0.5 if swing > 0.0 else 0.0


def leans(gains: dict[str, NDArray[np.float64]], years: NDArray[np.float64]) -> Leans:
    """Read the strategy (its funds' daily gains summed) whole and without its best parts."""
    if not gains:
        raise ValueError("leans needs the daily gain of at least one fund")
    total = np.sum(list(gains.values()), axis=0)
    shares = {name: float(g.sum()) for name, g in gains.items()}
    best_fund = max(shares, key=lambda name: shares[name])
    rest = [g for name, g in gains.items() if name != best_fund]
    without_fund = _yearly(np.sum(rest, axis=0)) if rest else 0.0
    by_year = {int(y): float(total[years == y].sum()) for y in np.unique(years)}
    best_year = max(by_year, key=lambda y: by_year[y])
    return Leans(
        whole=_yearly(total),
        without_best_fund=without_fund,
        without_best_year=_yearly(total[years != best_year]),
        best_fund=best_fund,
        best_year=best_year,
    )
