"""Strategies that are one bet, named together, each with the one it moves most with (RB-790)."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from lab.judge_strategies import ONE_BET_OVER, _refuse_unequal_or_blank


def _moving_together(gains: dict[str, NDArray[np.float64]]) -> dict[tuple[str, str], float]:
    """Each pair of strategies that move at all, with the correlation of their daily gains."""
    _refuse_unequal_or_blank(gains)
    moving = [n for n in gains if np.ptp(gains[n]) > 0]
    return {
        (one, other): float(np.corrcoef(gains[one], gains[other])[0, 1])
        for i, one in enumerate(moving)
        for other in moving[i + 1 :]
    }


def groups(gains: dict[str, NDArray[np.float64]]) -> list[list[str]]:
    """The groups of strategies that are one bet: pairs over `ONE_BET_OVER`, joined through a third.

    The same rule as `judge_strategies.bets`, so the groups are as many as its count.
    """
    root = {name: name for name in gains}

    def find(name: str) -> str:
        while root[name] != name:
            name = root[name]
        return name

    for (one, other), corr in _moving_together(gains).items():
        if corr > ONE_BET_OVER:
            root[find(one)] = find(other)
    found: dict[str, list[str]] = {}
    for name in gains:
        found.setdefault(find(name), []).append(name)
    return list(found.values())


def nearest(gains: dict[str, NDArray[np.float64]]) -> dict[str, tuple[str, float]]:
    """For each strategy, the other it moves most with and that correlation.

    A strategy that never moves, or has no other to compare, is absent: it has no nearest.
    """
    best: dict[str, tuple[str, float]] = {}
    for (one, other), corr in _moving_together(gains).items():
        for name, mate in ((one, other), (other, one)):
            if name not in best or corr > best[name][1]:
                best[name] = (mate, corr)
    return best
