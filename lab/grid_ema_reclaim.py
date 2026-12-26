"""His EMA pullback and reclaim for a block of settings on whole arrays, in its own file (RB-880).

A setting is a trend average, an entry average under it, an RSI length and an RSI max: out of the
market, buy the close back over the entry average (it was at or under it the bar before) while it
stands over the trend average and Wilder's RSI is at or under its max; in it, stay until a close
under the trend average. Reads no later bar, and nothing of the fast engine. A bar floating point
cannot call is marked unsure, never guessed.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from lab.grid_zscore import _DOUBT

Mask = NDArray[np.bool_]
Series = NDArray[np.float64]


def _average(close: Series, size: int, weight: float) -> Series:
    """The average seeded with the plain mean of the first `size` closes, then each close taken
    in at `weight`; NaN before it is seeded."""
    out = np.full(len(close), np.nan)
    if len(close) >= size:
        value = float(close[:size].mean())
        out[size - 1] = value
        for at in range(size, len(close)):
            value += (float(close[at]) - value) * weight
            out[at] = value
    return out


def _exponential(close: Series, size: int) -> Series:
    """The standard exponential average: each new close weighted two parts in `size + 1`."""
    return _average(close, size, 2 / (size + 1))


def _rsi_parts(close: Series, size: int) -> tuple[Series, Series]:
    """Wilder's smoothed gain and loss per bar, NaN until `size` changes have been seen."""
    change = np.diff(close, prepend=np.nan)
    parts = []
    for flow in (np.maximum(change, 0.0), np.maximum(-change, 0.0)):
        out = np.full(len(close), np.nan)
        if len(close) > size:
            value = float(flow[1 : size + 1].mean())
            out[size] = value
            for at in range(size + 1, len(close)):
                value = (value * (size - 1) + float(flow[at])) / size
                out[at] = value
        parts.append(out)
    return parts[0], parts[1]


def _near(left: Series, right: Series) -> Mask:
    """Whether two series are too close for floating point to say which is over."""
    near: Mask = np.abs(left - right) <= _DOUBT * np.maximum(np.abs(left), np.abs(right))
    return near


def _calm(close: Series, setting: tuple[int, int, int, int]) -> tuple[Mask, Mask, Mask]:
    """One setting's: buy if out, stay if in, and unsure, per bar."""
    trend_size, entry_size, rsi_size, most = setting
    trend, fast = _exponential(close, trend_size), _exponential(close, entry_size)
    over_fast = close > fast  # a close against an average not yet seeded is not over it
    before = np.concatenate(([False], ~over_fast[:-1] & ~np.isnan(fast[:-1])))
    gain, loss = _rsi_parts(close, rsi_size)
    gap = gain * (100 - most) - loss * most
    lost = loss > 0  # nothing lost is an RSI of 100, over any max
    doubt = np.where(lost, np.abs(gap) <= _DOUBT * (gain * (100 - most) + loss * most), False)
    low = lost & (gap <= 0)  # NaN until seeded, and not at or under then
    unsure = np.nan_to_num(_near(close, trend) | _near(close, fast), nan=0.0).astype(bool)
    unsure |= np.concatenate(([False], unsure[:-1] & ~np.isnan(fast[:-1])))
    unsure |= doubt.astype(bool)
    return before & over_fast & (close > trend) & low, ~(close < trend), unsure


def family(close: Series, settings: Sequence[tuple[int, int, int, int]]) -> tuple[Mask, Mask, Mask]:
    """One row per (trend average, entry average, RSI length, RSI max) setting: whether the rule
    would buy if out, whether it stays if in, and whether the bar is unsure."""
    rows = []
    for setting in settings:
        trend, entry, rsi, _ = setting
        if min(entry, rsi) < 2 or entry >= trend:
            raise ValueError(
                f"an entry average under the trend and lengths of 2 or more: {setting}"
            )
        rows.append(_calm(close, setting))
    shape = (len(settings), len(close))
    enter, stay, unsure = (
        np.array([row[k] for row in rows], dtype=np.bool_).reshape(shape) for k in range(3)
    )
    return enter, stay, unsure
