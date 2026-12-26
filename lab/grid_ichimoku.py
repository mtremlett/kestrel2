"""Ichimoku cloud for the fast grid engine, a block of settings on whole arrays (RB-833).

A setting is a short, middle and long span. A span's mid line is half the highest high plus the
lowest low over it; the cloud is drawn ahead, so each edge at bar t is the one worked out the
middle span of bars earlier. In the market when the close stands above both edges and the short
line is above the middle line; out before the middle and long spans have both passed.
Everything is kept at twice the mid line (high plus low), so the compare is in whole numbers.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from numpy.typing import NDArray


def _span(high: NDArray[np.float64], low: NDArray[np.float64], n: int) -> NDArray[np.float64]:
    """Highest high plus lowest low over the n bars ending at each bar; NaN until n bars passed."""
    out = np.full(len(high), np.nan)
    if n <= len(high):
        windows = sliding_window_view(high, n).max(axis=1) + sliding_window_view(low, n).min(axis=1)
        out[n - 1 :] = windows
    return out


def held(
    high: NDArray[np.float64],
    low: NDArray[np.float64],
    close: NDArray[np.float64],
    settings: Sequence[tuple[int, int, int]],
) -> NDArray[np.bool_]:
    """One row per setting: True after each bar the rule is in the market; reads no later bar."""
    out = np.zeros((len(settings), len(close)), dtype=np.bool_)
    for row, (short, middle, long_) in enumerate(settings):
        if min(short, middle, long_) < 1:
            raise ValueError(f"ichimoku spans must be at least 1, got {(short, middle, long_)}")
        s, m, lg = (_span(high, low, n) for n in (short, middle, long_))
        edge = np.maximum(s + m, 2 * lg)
        first = long_ - 1 + middle
        if first >= len(close):
            continue
        shown = edge[: len(close) - middle]
        with np.errstate(invalid="ignore"):
            out[row, first:] = (4 * close[first:] > shown[first - middle :]) & (
                s[first:] > m[first:]
            )
    return out
