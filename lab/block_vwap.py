"""block_vwap - the spec book's VWAP blocks, kept apart from `lab.blocks` (which has no room):
the close under the volume-weighted average price of the bars since an anchor, this one's
included. The anchor is the session's first bar (a session is a bar's day), the week's (from
its Monday), or the last swing high or low of `n` bars. A bar weighs its typical price,
(high + low + close) / 3, times its volume, so one of no volume adds nothing, and with no
volume since the anchor there is no average and nothing fires. The comparison is made as
`3 * close * volume < sum((high + low + close) * volume)`, never rounded. The earnings anchor
is not built: no free source of earnings dates (paid data after profit)."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from desk.strategy import ZERO
from lab.block_base import Block


def weight(bar: Bar) -> Decimal:
    """Three times the bar's typical price, times its volume."""
    return (bar.high + bar.low + bar.close) * bar.volume


def monday(day: date) -> date:
    """The Monday of the day's week: the week's anchor."""
    return day - timedelta(day.weekday())


class _Since(Block):
    """Fires on a close under the VWAP since the first bar of its period, `period` naming it."""

    def __init__(self, period: Callable[[date], date]) -> None:
        self._period = period
        self._at: date | None = None  #: the period of the last bar seen
        self._worth, self._volume = ZERO, 0

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        if self._period(bar.day) != self._at:
            self._at, self._worth, self._volume = self._period(bar.day), ZERO, 0
        self._worth += weight(bar)
        self._volume += bar.volume
        return 3 * bar.close * self._volume < self._worth


class UnderVwap(_Since):
    """Fires on a close under the session's VWAP."""

    def __init__(self) -> None:
        super().__init__(lambda day: day)


class UnderWeekVwap(_Since):
    """Fires on a close under the VWAP anchored to the week's first bar."""

    def __init__(self) -> None:
        super().__init__(monday)


class UnderSwingVwap(Block):
    """Fires on a close under the VWAP anchored to the latest bar holding the lowest low (or,
    given `high`, the highest high) of the last `n` bars; not before `n` bars are seen."""

    def __init__(self, n: int, high: bool) -> None:
        self._bars: deque[tuple[Decimal, Decimal, int]] = deque(maxlen=n)
        self._high = high

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        self._bars.append((-bar.high if self._high else bar.low, weight(bar), bar.volume))
        if len(self._bars) < (self._bars.maxlen or 0):
            return False
        levels = [level for level, _, _ in self._bars]
        since = list(self._bars)[len(levels) - 1 - levels[::-1].index(min(levels)) :]
        worth, volume = sum(w for _, w, _ in since), sum(v for _, _, v in since)
        return 3 * bar.close * volume < worth
