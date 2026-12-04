"""block_daily - a sub-daily row's view of the daily chart: the close over the `n`-day exponential
average of the daily closes of the days BEFORE the bar's own (B3). A day's close is its last
bar's close, known only once a later day's bar is seen, so an hour never reads its own day's
close, nor any later one. On daily bars that is the average up to the bar before. Both
readings live here: the desk's block, bar by bar in exact decimals, and the fast engine's
firing on whole arrays, sure of its comparison or refusing with `TooClose`."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import numpy as np

from desk.store import Bar
from desk.strategy import _Exponential
from lab.block_base import Block
from lab.fast_bands import Params
from lab.fast_parts import _ema
from lab.grid import Bools, Floats, Prices, _sure


class OverDailyEma(Block):
    """Fires while the bar's close is over the `n`-day exponential average of the daily closes
    of the days before its own; not before `n` such days are closed."""

    def __init__(self, n: int) -> None:
        self._ema, self._day = _Exponential(n), date.min
        self._last: Decimal | None = None  #: the close of the newest bar of the open day
        self._mean: Decimal | None = None  #: the average of the closed days

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        if bar.day != self._day and self._last is not None:
            self._mean = self._ema.add(self._last)  #: the day before has closed
        self._day, self._last = bar.day, bar.close
        return self._mean is not None and bar.close > self._mean


def over_daily_ema(p: Prices, volumes: Floats, days: Floats, params: Params) -> Bools:  # noqa: ARG001 - the volumes unread
    """Whether each bar's close is over the `n`-day exponential average of the closes of the
    days before its own, bar by bar: `days` are the bars' day ordinals, in order."""
    n = int(params["n"])
    total = len(p.close)
    ends = np.flatnonzero(np.diff(days)) if total else np.empty(0, dtype=np.int64)
    closed = np.searchsorted(ends, np.arange(total), side="left")  #: days closed before each
    means = _ema(p.close[ends], n)  #: after the n-th closed day, then one per day
    out = np.zeros(total, dtype=np.bool_)
    ready = np.flatnonzero(closed >= n)
    if ready.size:
        mean, close = means[closed[ready] - n], p.close[ready]
        out[ready] = _sure(p, close - mean, np.abs(close) + np.abs(mean), np.inf) > 0
    return out
