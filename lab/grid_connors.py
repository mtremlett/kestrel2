"""Four of Connors' dip-buying strategies for a block of settings on whole arrays.

Both buy only above the 200-day plain average of the close. Double seven (entry days, exit days)
buys a close that is the lowest of the last `entry` closes and sells one that is the highest of
the last `exit`. Three lower highs and lows (run days, exit days) buys after `run` days in a row,
each with a lower high and a lower low, and sells a close over its `exit`-day average.
The two-day RSI (buy under, exit days) buys a 2-day RSI under
`buy` and sells a close over its `exit`-day average. Percent b (low, run, high, in per cent)
buys after `run` closes under `low` of the 20-day bands and sells over `high`. A count
holds the bar itself, nothing fires before its window is full, and no later bar is read. It
reads nothing of the fast engine; a bar floating point cannot call is marked unsure.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from numpy.typing import NDArray

from desk.eponymous_connors import WINDOW  # the book's Bollinger days
from desk.eponymous_connors_three_day_high_low import TREND  # the books' 200 days
from lab import grid_bands_revert
from lab.grid_rsi_revert import _beyond, _smoothed
from lab.grid_zscore import _DOUBT, Mask

Line = NDArray[np.float64]
Answer = tuple[Mask, Mask, Mask]  #: per setting and bar: buys if out, stays if in; per bar: unsure

_CONNORS_DAYS = [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 21, 24, 27, 30]
#: these families' waves (`search_waves`), neighbours a tenth or more apart
CONNORS_WAVES = {
    "connors_double_7": {"values": [_CONNORS_DAYS, _CONNORS_DAYS]},
    "connors_three_day_high_low": {"values": [[1, 2, 3, 4, 5, 6, 7], _CONNORS_DAYS]},
    "connors_rsi2": {"values": [_CONNORS_DAYS, _CONNORS_DAYS]},
    "connors_percent_b": {
        "values": [[5, 10, 15, 20, 25, 30], [1, 2, 3, 4, 5], [50, 60, 70, 80, 90]]
    },
}


def _full(values: Mask, total: int) -> Mask:
    """Values that start when the first window is full, false before it."""
    out = np.zeros(total, dtype=np.bool_)
    out[total - len(values) :] = values
    return out


def _windows(values: Line, days: int) -> Line:
    """Row n holds the `days` values that end at bar n + days - 1; none for a short line."""
    return sliding_window_view(values, days) if len(values) >= days else np.empty((0, days))


def _over_average(close: Line, days: int, exact: bool) -> tuple[Mask, Mask]:
    """Per bar: the close is over its `days` average, and whether that cannot be said. The close
    times the days is held against the sum; `exact` says the closes are whole steps small enough to
    add without rounding."""
    sums = _windows(close, days).sum(axis=1)
    margin = close[days - 1 :] * days - sums
    near = np.zeros(len(sums), dtype=np.bool_) if exact else np.abs(margin) <= _DOUBT * np.abs(sums)
    return _full(margin > 0, len(close)), _full(near, len(close))


def _extreme(close: Line, days: int, lowest: bool) -> Mask:
    """Per bar: the close is the lowest (or highest) of the last `days` closes."""
    windows = _windows(close, days)
    edge = windows.min(axis=1) if lowest else windows.max(axis=1)
    last = close[days - 1 :]
    return _full(last <= edge if lowest else last >= edge, len(close))


def _lower_run(high: Line, low: Line, days: int) -> Mask:
    """Per bar: this and the `days - 1` bars before it each made a lower high and lower low."""
    lower = np.zeros(len(high), dtype=np.float64)
    lower[1:] = (high[1:] < high[:-1]) & (low[1:] < low[:-1])
    return _full(_windows(lower, days).all(axis=1), len(high))


def double_seven(close: Line, settings: Sequence[tuple[int, ...]], exact: bool) -> Answer:
    """Settings (entry days, exit days)."""
    trend, unsure = _over_average(close, TREND, exact)
    enter = [_extreme(close, entry, lowest=True) & trend for entry, _ in settings]
    stay = [~_extreme(close, leave, lowest=False) for _, leave in settings]
    return np.array(enter), np.array(stay), unsure


def three_day_high_low(
    high: Line, low: Line, close: Line, settings: Sequence[tuple[int, ...]], exact: bool
) -> Answer:
    """Settings (run days, exit days)."""
    trend, unsure = _over_average(close, TREND, exact)
    enter = [_lower_run(high, low, run) & trend for run, _ in settings]
    stay = []
    for _, leave in settings:
        over, doubt = _over_average(close, leave, exact)
        stay.append(~over)
        unsure = unsure | doubt
    return np.array(enter), np.array(stay), unsure


def two_day_rsi(close: Line, settings: Sequence[tuple[int, ...]], exact: bool) -> Answer:
    """Settings (RSI to buy under, exit days)."""
    trend, unsure = _over_average(close, TREND, exact)
    gain, loss = _smoothed(close, 2)
    enter, stay = [], []
    for buy, leave in settings:
        _, under, doubt = _beyond(gain, loss, buy)
        over, near = _over_average(close, leave, exact)
        enter.append(under & trend)
        stay.append(~over)
        unsure = unsure | doubt | near
    return np.array(enter), np.array(stay), unsure


def percent_b(close: Line, settings: Sequence[tuple[int, ...]], exact: bool) -> Answer:
    """Settings (low point, run days, high point), the points in per cent of the bands."""
    trend, unsure = _over_average(close, TREND, exact)
    bands = [(WINDOW, low, run, high) for low, run, high in settings]
    enter, stay, doubt = grid_bands_revert.family(close, bands)
    return enter & trend, stay, unsure | doubt.any(axis=0)
