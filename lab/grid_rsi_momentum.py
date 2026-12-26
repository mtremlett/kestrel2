"""His RSI momentum over an exponential average for many settings at once, in its own file (RB-880).

A setting is the trend average, the exit average, the RSI length, the buy level and the sell
level. Out of the market: buy as Wilder's RSI crosses over the buy level (over it on this bar,
at or under it on the bar before, both read) with the close over the trend average. In it: stay
until the RSI is over the sell level or the close is under the exit average. Reads no later bar,
and reads nothing of the fast engine. A bar floating point cannot call is marked unsure.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from lab.grid_zscore import _DOUBT, Mask

Floats = NDArray[np.float64]


def _average(close: Floats, n: int) -> Floats:
    """The `n`-bar exponential average after each bar, seeded by the first `n` closes' mean."""
    out = np.full(len(close), np.nan)
    if len(close) >= n:
        out[n - 1] = value = float(close[:n].sum()) / n
        for bar in range(n, len(close)):
            value += (float(close[bar]) - value) * 2 / (n + 1)
            out[bar] = value
    return out


def _smooth(change: Floats, n: int) -> Floats:
    """Wilder's `n`-bar smoothing of the changes, over all bars: NaN before bar `n`."""
    out = np.full(len(change) + 1, np.nan)
    if len(change) >= n:
        out[n] = value = float(change[:n].sum()) / n
        for bar in range(n, len(change)):
            value = (value * (n - 1) + float(change[bar])) / n
            out[bar + 1] = value
    return out


def _over(close: Floats, n: int, pct: int) -> tuple[Mask, Mask, Mask]:
    """Per bar: whether the `n`-bar RSI is over `pct` (100 while nothing was lost), whether it
    is read yet, and whether floating point cannot say which side of `pct` it is."""
    change = np.diff(close)
    gain, loss = _smooth(np.maximum(change, 0), n), _smooth(np.maximum(-change, 0), n)
    read = ~np.isnan(gain)
    gap = np.where(read, gain * (100 - pct) - loss * pct, 0.0)
    size = np.where(read, gain * (100 - pct) + loss * pct, 0.0)
    lost = read & (loss > 0)
    return ~lost & read | (lost & (gap > 0)), read, lost & (np.abs(gap) <= _DOUBT * size)


def _beside(close: Floats, line: Floats) -> tuple[Mask, Mask, Mask]:
    """Whether each close is over its average, whether under it, and whether floating point
    cannot say: false on all three before the average is seeded."""
    with np.errstate(invalid="ignore"):
        near = np.abs(close - line) <= _DOUBT * (np.abs(close) + np.abs(line))
        return (close > line) & ~near, (close < line) & ~near, near


def family(close: Floats, settings: Sequence[tuple[int, ...]]) -> tuple[Mask, Mask, Mask]:
    """One row per setting (trend, exit, RSI length, buy, sell): whether it buys if out, stays if
    in, and whether the bar is unsure, after each bar. Reads no later bar."""
    enter, stay, unsure = [], [], []
    for trend, leave, length, buy, sell in settings:
        up_buy, read, doubt_buy = _over(close, length, buy)
        up_sell, _, doubt_sell = _over(close, length, sell)
        over_trend, _, doubt_trend = _beside(close, _average(close, trend))
        _, under_exit, doubt_exit = _beside(close, _average(close, leave))
        crossed = up_buy & ~np.r_[False, up_buy[:-1]] & np.r_[False, read[:-1]]
        enter.append(crossed & over_trend)
        stay.append(~(up_sell | under_exit))
        doubt_cross = doubt_buy | np.r_[False, doubt_buy[:-1]]
        unsure.append(doubt_cross | doubt_sell | doubt_trend | doubt_exit)
    shape = (len(settings), len(close))
    rows = [np.array(r, dtype=np.bool_).reshape(shape) for r in (enter, stay, unsure)]
    return rows[0], rows[1], rows[2]
