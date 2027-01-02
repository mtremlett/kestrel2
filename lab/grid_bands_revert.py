"""His Bollinger band mean reversion for many settings at once on whole arrays, in its own file.

A setting is the band length, a low and a high point of the bands in per cent, and a run of bars.
%b is where the close sits in the bands of the last `n` closes: 0 at the lower band (2 deviations
under the average), 1 at the upper. Out of the market: buy once %b has been under the low point on
`run` bars in a row, this one the last. In it: stay until %b is over the high point. A window whose
closes are all equal has no bands and does not fire. Reads no later bar, nothing of the fast
engine; a bar floating point cannot call is marked unsure, never guessed (RB-879).

His reversion over its EMA is the second rule here: a setting is the band length, the width in
tenths of a population deviation, and the EMA's length. Out of the market: buy on the first bar
the close is both under the lower band and over the EMA. In it: stay until a close over the
middle band.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from numpy.typing import NDArray

from lab.grid_ema_reclaim import _exponential
from lab.grid_zscore import _DOUBT, Mask

Floats = NDArray[np.float64]

#: the wave of the rule over its EMA (`search_waves`)
EMA_BAND_WAVES = {
    "bbands_ema_revert": {
        "values": [
            [10, 12, 15, 18, 22, 26, 30],
            [15, 17, 20],
            [5, 7, 10, 13, 17, 23, 30, 39, 51, 65, 85, 110, 145, 201],
        ]
    },
}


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


def _under(close: Floats, n: int, tenths: int) -> tuple[Mask, Mask, Mask]:
    """Per bar: whether the close is under the lower band, whether it is over the middle, and
    whether floating point cannot say; none of them before `n` closes, or on a flat window."""
    under, over, unsure = (np.zeros(len(close), dtype=np.bool_) for _ in range(3))
    if len(close) < n:
        return under, over, unsure
    win = sliding_window_view(close, n)
    total, top = win.sum(axis=1), np.abs(win).max(axis=1)
    gap = total - n * win[:, -1]  # n times how far the close is under the middle
    squares = ((n * win - total[:, None]) ** 2).sum(axis=1)
    left, right = 100 * n * gap * gap, tenths * tenths * squares
    live = win.max(axis=1) != win.min(axis=1)
    near = _DOUBT * n * top
    exact = (win == np.round(win)).all(axis=1)  # whole numbers sum exactly: a tie is a tie
    tail = slice(n - 1, None)
    under[tail] = live & (gap > 0) & (left > right)
    over[tail] = live & (gap < 0)
    unsure[tail] = live & (
        (squares <= n * near * near)
        | (~exact & (np.abs(gap) <= near))
        | (np.abs(left - right) <= _DOUBT * (left + right))
    )
    return under, over, unsure


def ema_family(close: Floats, settings: Sequence[tuple[int, ...]]) -> tuple[Mask, Mask, Mask]:
    """One row per (band length, width in tenths, EMA length) setting: whether it buys if out,
    stays if in, and whether the bar is unsure, after each bar. Reads no later bar."""
    if any(n < 2 or tenths < 1 or length < 1 for n, tenths, length in settings):
        raise ValueError(f"band length under 2, or a width or EMA length under 1: {settings}")
    averages = {n: _exponential(close, n) for n in {length for _, _, length in settings}}
    bands = {(n, k): _under(close, n, k) for n, k, _ in settings}
    enter, stay, unsure = [], [], []
    for n, tenths, length in settings:
        under, over, doubt = bands[n, tenths]
        average = averages[length]  # NaN until seeded: no close is over it
        both = under & (close > average)
        enter.append(both & ~np.r_[False, both][:-1])
        stay.append(~over)
        unsure.append(doubt | (under & (np.abs(close - average) <= _DOUBT * np.abs(close))))
    shape = (len(settings), len(close))
    rows = [np.array(r, dtype=np.bool_).reshape(shape) for r in (enter, stay, unsure)]
    return rows[0], rows[1], rows[2]
