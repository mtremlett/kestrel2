"""His Bollinger band mean reversions for many settings at once on whole arrays, in its own file.

Two rules, each answered by its own function. The band rule (`family`, RB-879): a setting is the
band length, a low and a high point of the bands in per cent, and a run of bars. %b is where the
close sits in the bands of the last `n` closes: 0 at the lower band (2 deviations under the
average), 1 at the upper. Out of the market: buy once %b has been under the low point on `run` bars
in a row, this one the last. In it: stay until %b is over the high point. A window whose closes are
all equal has no bands and does not fire.

The band-and-EMA rule (`ema_family`, RB-956): a setting is the band length, the deviations in
tenths and the EMA length. Out of the market: buy the first bar the close is under the lower band
with the close over its EMA; a close under the band on the next bar is no second signal. In it:
stay until the close is over the middle band.

Neither reads the fast engine or a later bar: the EMAs are handed in, worked out by the cell. A
bar floating point cannot call is marked unsure, never guessed.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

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


def _windows(close: Floats, n: int) -> tuple[Floats, Floats, Mask, Mask, Floats]:
    """Per bar from the n-th on: the last n closes' average, their population deviation, whether
    they are flat (no bands, and no trade), whether floating point cannot read their bands, and
    their largest close in size (the scale a floating comparison is doubtful within)."""
    total = len(close)
    mean, dev, top = (np.full(total, np.nan) for _ in range(3))
    flat, thin = np.zeros(total, dtype=np.bool_), np.zeros(total, dtype=np.bool_)
    if total >= n:
        win = sliding_window_view(close, n)
        mean[n - 1 :] = win.mean(axis=1)
        dev[n - 1 :] = np.sqrt(((win - mean[n - 1 :, None]) ** 2).mean(axis=1))
        top[n - 1 :] = np.abs(win).max(axis=1)
        flat[n - 1 :] = win.max(axis=1) == win.min(axis=1)
        thin[n - 1 :] = ~flat[n - 1 :] & (dev[n - 1 :] <= _DOUBT * top[n - 1 :])
    return mean, dev, flat, thin, top


def ema_family(
    close: Floats, averages: Mapping[int, Floats], settings: Sequence[tuple[int, float, int]]
) -> tuple[Mask, Mask, Mask]:
    """One row per (band length, deviations, EMA length) setting: whether the rule buys if out,
    stays if in, and whether the bar is unsure, after each bar. `averages` holds each EMA length's
    average after every bar, NaN until seeded. Reads no later bar; a close on the middle band sells
    nothing, and a bar floating point cannot call is marked unsure, never guessed."""
    shape = (len(settings), len(close))
    enter, unsure = np.zeros(shape, dtype=np.bool_), np.zeros(shape, dtype=np.bool_)
    stay = np.ones(shape, dtype=np.bool_)
    windows: dict[int, tuple[Floats, Floats, Mask, Mask, Floats]] = {}
    for row, (n, deviations, trend) in enumerate(settings):
        if n < 2 or trend < 1:
            raise ValueError(f"band length must be at least 2 and EMA length 1, got {n}, {trend}")
        if n not in windows:
            windows[n] = _windows(close, n)
        mean, dev, flat, thin, top = windows[n]
        ema = averages[trend]
        lower = mean - deviations * dev
        live = ~flat & ~thin & ~np.isnan(mean) & ~np.isnan(ema)
        under = live & (close < lower) & (close > ema)
        enter[row] = under & ~np.r_[False, under[:-1]]
        stay[row] = ~(close > mean)
        doubt_mean = ~flat & (np.abs(close - mean) <= _DOUBT * top)
        near = _DOUBT * top
        doubt_buy = live & ((np.abs(close - lower) <= near) | (np.abs(close - ema) <= near))
        unsure[row] = thin | doubt_mean | doubt_buy
    return enter, stay, unsure
