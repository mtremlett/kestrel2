"""His Bollinger band mean reversion for many settings at once on whole arrays, in its own file.

A setting is the band length, a low and a high point of the bands in per cent, and a run of bars.
%b is where the close sits in the bands of the last `n` closes: 0 at the lower band (2 deviations
under the average), 1 at the upper. Out of the market: buy once %b has been under the low point on
`run` bars in a row, this one the last. In it: stay until %b is over the high point. A window whose
closes are all equal has no bands and does not fire. Reads no later bar, nothing of the fast
engine; a bar floating point cannot call is marked unsure, never guessed (RB-879).
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from numpy.typing import NDArray

from lab.grid_zscore import _DOUBT, Mask

Floats = NDArray[np.float64]


def _beside(close: Floats, n: int, pct: int) -> tuple[Mask, Mask, Mask]:
    """Per bar: whether %b is under `pct` per cent, whether it is over, and whether floating
    point cannot say which side it is (a window all but flat, or %b on the point)."""
    under, over, unsure = (np.zeros(len(close), dtype=np.bool_) for _ in range(3))
    if len(close) < n:
        return under, over, unsure
    win = sliding_window_view(close, n)
    mean = win.mean(axis=1)
    dev = np.sqrt(((win - mean[:, None]) ** 2).mean(axis=1))
    flat = win.max(axis=1) == win.min(axis=1)
    thin = ~flat & (dev <= _DOUBT * np.abs(win).max(axis=1))
    with np.errstate(divide="ignore", invalid="ignore"):
        b = 0.5 + (win[:, -1] - mean) / (4 * dev)
    live = ~flat & ~thin
    point = pct / 100
    tail = slice(n - 1, None)
    under[tail] = live & (b < point)
    over[tail] = live & (b > point)
    unsure[tail] = thin | (live & (np.abs(b - point) <= _DOUBT))
    return under & ~unsure, over & ~unsure, unsure


def _count(mask: Mask, run: int) -> NDArray[np.int64]:
    """How many of the last `run` bars, this one included, `mask` held on."""
    total = np.cumsum(mask, dtype=np.int64)
    before: NDArray[np.int64] = np.r_[np.zeros(run, dtype=np.int64), total][: len(mask)]
    return total - before


def family(close: Floats, settings: Sequence[tuple[int, ...]]) -> tuple[Mask, Mask, Mask]:
    """One row per (band length, low point, run, high point) setting: whether it buys if out,
    stays if in, and whether the bar is unsure, after each bar. Reads no later bar."""
    enter, stay, unsure = [], [], []
    for n, low, run, high in settings:
        if n < 2 or run < 1:
            raise ValueError(f"band length must be at least 2 and run at least 1, got {n}, {run}")
        under, _, doubt_low = _beside(close, n, low)
        _, over, doubt_high = _beside(close, n, high)
        enter.append(_count(under, run) == run)
        stay.append(~over)
        unsure.append((_count(doubt_low, run) > 0) | doubt_high)
    shape = (len(settings), len(close))
    rows = [np.array(r, dtype=np.bool_).reshape(shape) for r in (enter, stay, unsure)]
    return rows[0], rows[1], rows[2]
