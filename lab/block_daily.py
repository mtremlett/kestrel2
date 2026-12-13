"""block_daily - the spec book's daily filter for an hourly row (MTF_BUYSELL_COMBO, B3): an hour's
close over the `n`-day exponential average of the sessions closed before the hour's own day, so
no hour reads its own day's close. A session (a bar's day) closes at its last bar, so the hourly
bars carry the daily line themselves and no second feed can disagree with them. Kept apart from
`lab.blocks` (which has no room)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from desk.store import Bar
from desk.strategy import _Exponential
from lab.block_base import Block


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
