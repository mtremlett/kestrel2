"""Rate-of-change momentum for the fast grid engine, a block of settings on whole arrays (RB-833).

A setting is a length and a level in per cent: in the market when the close has risen over
that many bars by more than the level, out otherwise, and out before the length has passed.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray


def held(close: NDArray[np.float64], settings: Sequence[tuple[int, int]]) -> NDArray[np.bool_]:
    """One row per setting: True after each bar the rule is in the market; reads no later bar."""
    out = np.zeros((len(settings), len(close)), dtype=np.bool_)
    for row, (length, level) in enumerate(settings):
        if length < 1:
            raise ValueError(f"rate-of-change length must be at least 1, got {length}")
        if length < len(close):
            out[row, length:] = close[length:] * 100 > close[:-length] * (100 + level)
    return out
