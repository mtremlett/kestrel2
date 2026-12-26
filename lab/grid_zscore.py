"""His z-score mean reversion for a block of settings on whole arrays, in its own file (RB-825).

A setting is a length, an entry level and an exit level: out of the market, buy when the close
stands further under its length-bar average than the entry level in (population) standard
deviations; in it, stay until the close stands over the exit level. Reads no later bar, and
reads nothing of the fast engine. A bar floating point cannot call is marked unsure, never guessed.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from numpy.typing import NDArray

#: How near, relative to the sums compared, a floating comparison must be to be called unsure.
_DOUBT = 1e-9

Mask = NDArray[np.bool_]


def _beyond(win: NDArray[np.float64], level: float, over: bool) -> tuple[Mask, Mask]:
    """Per window of bars: whether the last close is beyond `level` deviations on its side, and
    whether floating point cannot say (a flat window, a close on the average or on the level)."""
    n = win.shape[1]
    total = win.sum(axis=1)
    gap = n * win[:, -1] - total
    gap = gap if over else -gap
    squares = ((n * win - total[:, None]) ** 2).sum(axis=1)
    left, right = n * gap * gap, level * level * squares
    near = _DOUBT * n * np.abs(win).max(axis=1)
    unsure = (np.abs(gap) <= near) | (squares <= n * near * near)
    unsure |= np.abs(left - right) <= _DOUBT * (left + right)
    return (gap > 0) & (squares > 0) & (left > right), unsure


def family(
    close: NDArray[np.float64], settings: Sequence[tuple[int, Decimal, Decimal]]
) -> tuple[Mask, Mask, Mask]:
    """One row per (length, buy under minus this z, stay until over this z) setting: whether the
    rule would buy if out, whether it stays if in, and whether the bar is unsure."""
    shape = (len(settings), len(close))
    enter, unsure = np.zeros(shape, dtype=np.bool_), np.zeros(shape, dtype=np.bool_)
    stay = np.ones(shape, dtype=np.bool_)
    for row, (length, z_in, z_out) in enumerate(settings):
        if length < 2:
            raise ValueError(f"z-score length must be at least 2, got {length}")
        if len(close) < length:
            continue
        win = sliding_window_view(close, length)
        buy, doubt_in = _beyond(win, float(z_in), over=False)
        leave, doubt_out = _beyond(win, float(z_out), over=True)
        enter[row, length - 1 :] = buy
        stay[row, length - 1 :] = ~leave
        unsure[row, length - 1 :] = doubt_in | doubt_out
    return enter, stay, unsure
