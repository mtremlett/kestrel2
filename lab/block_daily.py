"""block_daily - the spec book's daily filter for an hourly row (MTF_BUYSELL_COMBO, B3): an hour's
close over the `n`-day exponential average of the sessions closed before the hour's own day, so
no hour reads its own day's close. A session (a bar's day) closes at its last bar, so the hourly
bars carry the daily line themselves and no second feed can disagree with them. Kept apart from
`lab.blocks` (which has no room), with its firing for `lab.fast` on whole arrays beside it."""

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
    """Fires on a close over the `n`-day exponential average of the sessions closed before this
    bar's day, each session's close its last bar's; not before `n` sessions have closed."""

    def __init__(self, n: int) -> None:
        self._ema = _Exponential(n)
        self._day: date | None = None
        self._close: Decimal | None = None  #: the last close seen, the open session's so far
        self._mean: Decimal | None = None  #: the average through the last closed session

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        if bar.day != self._day and self._close is not None:
            self._mean = self._ema.add(self._close)  #: the session before has closed
        self._day, self._close = bar.day, bar.close
        return self._mean is not None and bar.close > self._mean


def over_daily_ema(p: Prices, volumes: Floats, days: Floats, params: Params) -> Bools:  # noqa: ARG001 - the volumes unread
    """Whether each close is over the `n`-day average of the sessions closed before its day:
    the average is worked over the sessions' last closes, and a bar of the k-th session reads
    its value through session k - 1, so a session's own bars never reach it."""
    n = int(params["n"])
    new = np.diff(days, prepend=np.nan) != 0  #: a session's first bar
    session = np.cumsum(new) - 1
    last = np.append(np.flatnonzero(new)[1:] - 1, len(days) - 1).astype(np.int64)
    mean, at = _ema(p.close[last] if len(days) else p.close, n), session - n
    out, ready = np.zeros(len(days), dtype=np.bool_), at >= 0
    close, read = p.close[ready], mean[at[ready]]
    out[ready] = _sure(p, close - read, np.abs(close) + np.abs(read), np.inf) > 0
    return out
