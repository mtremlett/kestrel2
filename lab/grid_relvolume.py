"""His heavy-volume breakout for the fast grid engine, a block of settings on whole arrays (RB-833).

A setting is a volume length, a multiple and a high length: the breakout fires on a bar whose
close is above the highest high of the high length bars before it and whose volume is above the
multiple of the mean volume of the volume length bars before it; nothing until both have passed.
A line whose volume is missing or below nothing is refused by name.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from numpy.typing import NDArray


def breakout_fires(
    line: str,
    high: NDArray[np.float64],
    close: NDArray[np.float64],
    volume: NDArray[np.float64],
    settings: Sequence[tuple[int, float, int]],
) -> NDArray[np.bool_]:
    """One row per setting: True on each bar the breakout fires; reads no later bar."""
    if not (np.isfinite(volume).all() and (volume >= 0).all()):
        raise ValueError(f"{line}: volume is missing or below nothing, the line is refused")
    size = len(close)
    total = np.concatenate(([0.0], np.cumsum(volume)))
    out = np.zeros((len(settings), size), dtype=np.bool_)
    for row, (vol_len, multiple, high_len) in enumerate(settings):
        if vol_len < 1 or high_len < 1:
            raise ValueError(f"{line}: lengths must be at least 1, got {vol_len} and {high_len}")
        start = max(vol_len, high_len)
        if start >= size:
            continue
        ahead = sliding_window_view(high, high_len)[start - high_len : size - high_len].max(axis=1)
        window = total[start:size] - total[start - vol_len : size - vol_len]
        heavy = volume[start:] * vol_len > multiple * window
        out[row, start:] = (close[start:] > ahead) & heavy
    return out
