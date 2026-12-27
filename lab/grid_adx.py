"""Wilder's ADX filter for the fast grid engine, a block of settings on whole arrays (RB-830).

A setting is a length and a level in per cent: true after each bar whose average directional
index over that length stands above the level, as the lab's `AdxOver` says it bar by bar.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray


def _smooth(values: NDArray[np.float64], n: int) -> NDArray[np.float64]:
    """Wilder's smoothing: the plain mean of the first `n`, then weight 1/n; NaN before."""
    out = np.full(len(values), np.nan)
    if len(values) < n:
        return out
    out[n - 1] = values[:n].mean()
    for i in range(n, len(values)):
        out[i] = (out[i - 1] * (n - 1) + values[i]) / n
    return out


def _row(
    high: NDArray[np.float64], low: NDArray[np.float64], n: int, pct: int
) -> NDArray[np.bool_]:
    """True after each bar the n-bar ADX is over `pct`; not before its first n spreads."""
    out = np.zeros(len(high), dtype=np.bool_)
    rise, fall = high[1:] - high[:-1], low[:-1] - low[1:]
    up = _smooth(np.where(rise > np.maximum(fall, 0), rise, 0.0), n)
    down = _smooth(np.where(fall > np.maximum(rise, 0), fall, 0.0), n)
    total = up + down
    with np.errstate(invalid="ignore", divide="ignore"):
        spread = np.where(total == 0, 0.0, 100 * np.abs(up - down) / total)
    spread = spread[n - 1 :]
    if len(spread) >= n:
        out[2 * n - 1 :] = _smooth(spread, n)[n - 1 :] > pct
    return out


def held(
    high: NDArray[np.float64], low: NDArray[np.float64], settings: Sequence[tuple[int, int]]
) -> NDArray[np.bool_]:
    """One row per setting: True after each bar the ADX is over its level; reads no later bar."""
    out = np.zeros((len(settings), len(high)), dtype=np.bool_)
    for row, (n, pct) in enumerate(settings):
        if n < 1:
            raise ValueError(f"ADX length must be at least 1, got {n}")
        out[row] = _row(high, low, n, pct)
    return out
