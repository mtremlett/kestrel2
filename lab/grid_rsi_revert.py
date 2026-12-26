"""His RSI mean reversion for a block of settings on whole arrays, in its own file (RB-880).

A setting is an RSI length, a trend-average length, a buy level and a sell level. Out of the
market it buys when Wilder's RSI is under the buy level and the close is over its exponential
trend average; in it, it stays until the RSI is over the sell level or the close is under the
average: the lab's `rsi_mean_revert` row. Reads no later bar, and nothing of the fast engine.
A bar floating point cannot call is marked unsure, never guessed.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from lab.grid_zscore import _DOUBT, Mask

Line = NDArray[np.float64]


def _smoothed(close: Line, length: int) -> tuple[Line, Line]:
    """Wilder's smoothed gain and loss of the changes, NaN until `length` changes are seen."""
    change = np.diff(close)
    gain, loss = np.maximum(change, 0.0), np.maximum(-change, 0.0)
    out = np.full((2, len(close)), np.nan)
    if len(change) >= length:
        for k, side in enumerate((gain, loss)):
            last = side[:length].mean()
            out[k, length] = last
            for t in range(length, len(change)):
                last = (last * (length - 1) + side[t]) / length
                out[k, t + 1] = last
    return out[0], out[1]


def _average(close: Line, length: int) -> Line:
    """The exponential average, seeded with the plain mean of the first `length`; NaN before."""
    out = np.full(len(close), np.nan)
    if len(close) >= length:
        last = close[:length].mean()
        out[length - 1] = last
        for t in range(length, len(close)):
            last += (close[t] - last) * 2 / (length + 1)
            out[t] = last
    return out


def _beyond(gain: Line, loss: Line, pct: int) -> tuple[Mask, Mask, Mask]:
    """Per bar: the RSI is over `pct`, it is under `pct`, and floating point cannot say which.
    No loss yet is an RSI of 100; an RSI not yet seen is neither over nor under."""
    with np.errstate(invalid="ignore"):
        gap = (100 - pct) * gain - pct * loss
        near = _DOUBT * ((100 - pct) * gain + pct * loss)
        lossless = loss == 0
        unsure = (np.abs(gap) <= near) & ~lossless
        over = ((gap > 0) | lossless) & ~unsure & ~np.isnan(gain)
        under = (gap < 0) & ~lossless & ~unsure
    return over, under, unsure & ~np.isnan(gain)


def family(close: Line, settings: Sequence[tuple[int, ...]]) -> tuple[Mask, Mask, Mask]:
    """One row per (RSI length, trend average, buy under, sell over) setting: whether the rule
    would buy if out, whether it stays if in, and whether the bar is unsure."""
    shape = (len(settings), len(close))
    enter, stay, unsure = (np.zeros(shape, dtype=np.bool_) for _ in range(3))
    rsis: dict[int, tuple[Line, Line]] = {}
    trends: dict[int, Line] = {}
    for row, setting in enumerate(settings):
        length, trend, buy, sell = setting
        if min(length, trend) < 2:
            raise ValueError(f"RSI and trend lengths must be at least 2, got {length}, {trend}")
        gain, loss = rsis.setdefault(length, _smoothed(close, length))
        mean = trends.setdefault(trend, _average(close, trend))
        with np.errstate(invalid="ignore"):
            tie = np.abs(close - mean) <= _DOUBT * np.abs(mean)
            above, below = (close > mean) & ~tie, (close < mean) & ~tie
        _, under, doubt_buy = _beyond(gain, loss, buy)
        over, _, doubt_sell = _beyond(gain, loss, sell)
        enter[row] = under & above
        stay[row] = ~(over | below)
        unsure[row] = doubt_buy | doubt_sell | tie
    return enter, stay, unsure
