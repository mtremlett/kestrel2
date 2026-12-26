"""His money flow mean reversion for a block of settings on whole arrays, in its own file (RB-879).

A setting is a money flow length, a buy level and a sell level. Out of the market it buys when
the Money Flow Index (100 times the money of the bars the typical price rose on over that of all
the bars it moved on, over the last `length` changes) is under the buy level; in it, it stays
until the index is over the sell level: the lab's `mfi_under` and `mfi_over` blocks. A window with
no money moved has no reading and does not fire. Reads no later bar. A bar floating point cannot
call is marked unsure, never guessed; a line with missing or negative volume is refused by name.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from numpy.typing import NDArray

from lab.grid_zscore import _DOUBT, Mask

Line = NDArray[np.float64]


def _windows(typical: Line, volume: Line, length: int) -> tuple[Line, Line]:
    """Per bar from `length`: the money of the rising bars and of all moving bars in the last
    `length` changes. A change within rounding of nothing is a hold: prices move by whole ticks."""
    change = np.diff(typical)
    tie = np.abs(change) <= _DOUBT * np.abs(typical[1:])
    flow = typical[1:] * volume[1:] * np.where(tie, 0.0, np.sign(change))
    rose = sliding_window_view(np.maximum(flow, 0.0), length).sum(axis=1)
    moved = sliding_window_view(np.abs(flow), length).sum(axis=1)
    return rose, moved


def _beyond(rose: Line, moved: Line, pct: int) -> tuple[Mask, Mask, Mask]:
    """Per window: the index is over `pct`, it is under `pct`, and floating point cannot say."""
    gap = 100 * rose - pct * moved
    unsure = (np.abs(gap) <= _DOUBT * (100 * rose + pct * moved)) & (moved > 0)
    seen = (moved > 0) & ~unsure
    return seen & (gap > 0), seen & (gap < 0), unsure


def family(
    high: Line,
    low: Line,
    close: Line,
    volume: Line,
    settings: Sequence[tuple[int, int, int]],
    *,
    line: str,
) -> tuple[Mask, Mask, Mask]:
    """One row per (length, buy under, sell over) setting: whether the rule would buy if out,
    whether it stays if in, and whether the bar is unsure."""
    if not (np.isfinite(volume).all() and (volume >= 0).all()):
        raise ValueError(f"{line}: volume is missing or below nothing, the line is refused")
    shape = (len(settings), len(close))
    enter, unsure = (np.zeros(shape, dtype=np.bool_) for _ in range(2))
    stay = np.ones(shape, dtype=np.bool_)
    typical = high + low + close
    seen: dict[int, tuple[Line, Line]] = {}
    for row, (length, buy, sell) in enumerate(settings):
        if length < 1:
            raise ValueError(f"{line}: the money flow length must be at least 1, got {length}")
        if len(close) <= length:
            continue
        rose, moved = seen.setdefault(length, _windows(typical, volume, length))
        _, under, doubt_buy = _beyond(rose, moved, buy)
        over, _, doubt_sell = _beyond(rose, moved, sell)
        enter[row, length:] = under
        stay[row, length:] = ~over
        unsure[row, length:] = doubt_buy | doubt_sell
    return enter, stay, unsure
