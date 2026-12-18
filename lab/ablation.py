"""ablation - WHICH CONDITION OF A PASSING RULE ADDS NO EDGE, each dropped in turn on the same days.

A rule is its conditions, each a yes or no for every day, and one return for every day. The
rule trades the days on which all hold. A condition is dropped alone and the days it alone kept
out are read: if the days it kept in did not earn more than those it turned away by two errors of
that gap, it adds no edge and is named idle. Costs are in the returns handed in."""

from __future__ import annotations

from math import sqrt

import numpy as np
from numpy.typing import NDArray

ERRORS = 2.0  #: errors by which the kept days must beat the turned-away days
FEWEST_DAYS = 2  #: days a side needs for a mean and an error


def _gap(kept: NDArray[np.float64], turned: NDArray[np.float64]) -> float:
    """Kept mean less turned-away mean, in errors of that gap (zero when too few days)."""
    if min(len(kept), len(turned)) < FEWEST_DAYS:
        return 0.0
    error = sqrt(float(kept.var(ddof=1)) / len(kept) + float(turned.var(ddof=1)) / len(turned))
    gap = float(kept.mean() - turned.mean())
    return gap / error if error > 0 else (float("inf") if gap > 0 else 0.0)


def idle(conditions: dict[str, NDArray[np.bool_]], returns: NDArray[np.float64]) -> list[str]:
    """The names of conditions whose loss leaves the rule's edge inside its own error."""
    names: list[str] = []
    for name in conditions:
        others = [m for n, m in conditions.items() if n != name]
        rest = np.logical_and.reduce(others) if others else np.ones(len(returns), dtype=bool)
        kept = rest & conditions[name]
        if _gap(returns[kept], returns[rest & ~conditions[name]]) < ERRORS:
            names.append(name)
    return names
