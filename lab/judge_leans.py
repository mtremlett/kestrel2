"""How a result reads without its best fund and without its best year (RB-791).

Told beside an answer, never a vote: no pass mark, rung or door moves.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Generic, TypeVar, cast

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


@dataclass(frozen=True)
class Printed:
    """A yearly gain over the year before the printed day and over the year from it on."""

    before: float
    after: float


def printed(gains: NDArray[np.float64], days: list[date], printed_day: date) -> Printed:
    """Split daily gains at the printed day; a side with no days is refused."""
    if len(days) != gains.size:
        raise ValueError(f"printed needs one day per gain, got {len(days)} and {gains.size}")
    year = timedelta(days=365)
    before = [g for g, d in zip(gains, days, strict=False) if printed_day - year <= d < printed_day]
    after = [g for g, d in zip(gains, days, strict=False) if printed_day <= d < printed_day + year]
    if not before or not after:
        raise ValueError(f"printed day {printed_day} has no days on one side of it")
    return Printed(
        before=float(np.mean(before)) * DAYS_A_YEAR, after=float(np.mean(after)) * DAYS_A_YEAR
    )


Key = TypeVar("Key", bound=tuple[float, ...])


@dataclass(frozen=True)
class Neighbours(Generic[Key]):
    """The figure at each setting one step from the chosen one, and the lowest of them."""

    figures: dict[Key, float]
    worst: float


def neighbours(grid: Mapping[Key, float], chosen: Key) -> Neighbours[Key]:
    """One step along each setting, inward only at an edge; an untried choice is refused."""
    if chosen not in grid:
        raise ValueError(f"setting {chosen} was never tried")
    figures: dict[Key, float] = {}
    for axis, here in enumerate(chosen):
        tried = sorted({key[axis] for key in grid})
        at = tried.index(here)
        for step in (at - 1, at + 1):
            if 0 <= step < len(tried):
                other = cast(Key, (*chosen[:axis], tried[step], *chosen[axis + 1 :]))
                if other in grid:
                    figures[other] = grid[other]
    if not figures:
        raise ValueError(f"setting {chosen} has no neighbouring setting tried")
    return Neighbours(figures=figures, worst=min(figures.values()))
