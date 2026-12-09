"""block_vwap - the spec book's VWAP blocks, kept apart from `lab.blocks` (which has no room):
the close against the volume-weighted average price of the bars since an anchor, this one's
included. The anchor is the session's first bar (a session is a bar's day), the week's (from
its Monday), or the last swing high or low of `n` bars. A bar weighs its typical price,
(high + low + close) / 3, times its volume, so one of no volume adds nothing, and with no
volume since the anchor there is no average and nothing fires. A buy fires on a close more
than `pct` per cent under it, a sell on a close back at or over it (his AVWAP_MEAN_REVERT),
each on whole sums, never rounded. No earnings anchor: no free source of earnings dates."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Mapping
from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from desk.strategy import ZERO
from lab.block_base import Block, Kind, Param, Spot

Sum = Decimal | int  #: the desk's decimals, or the fast engine's whole numbers of a place
Test = Callable[[Sum, int, Sum], bool]  #: a close, the volume since the anchor, its worth
_DISTANCE = Param(Decimal, 0, 50)  #: per cent under the average: his 0.2 to 2
#: The blocks anchored to the session: on daily bars each bar is its own session, its average
#: only its own typical price, so a row naming one trades five-minute bars (`lab.spec`)
SESSION = frozenset({"under_vwap", "back_over_vwap"})


def weight(bar: Bar) -> Decimal:
    """Three times the bar's typical price, times its volume."""
    return (bar.high + bar.low + bar.close) * bar.volume


def monday(day: date) -> date:
    """The Monday of the day's week: the week's anchor."""
    return day - timedelta(day.weekday())


def under(pct: Decimal) -> Test:
    """A close more than `pct` (top / bottom) per cent under the average, `worth` / 3 volume:
    `100 * bottom * (worth - 3 * close * volume) > top * worth` (none with no volume)."""
    top, bottom = pct.as_integer_ratio()
    return lambda close, volume, worth: 100 * bottom * (worth - 3 * close * volume) > top * worth


def back(close: Sum, volume: int, worth: Sum) -> bool:
    """A close at or over the average, there being one."""
    return volume > 0 and 3 * close * volume >= worth


class _Since(Block):
    """Fires as `test` says of the close and the bars since the first of its period, `period`
    naming it."""

    def __init__(self, period: Callable[[date], date], test: Test) -> None:
        self._period, self._test = period, test
        self._at: date | None = None  #: the period of the last bar seen
        self._worth, self._volume = ZERO, 0

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        if self._period(bar.day) != self._at:
            self._at, self._worth, self._volume = self._period(bar.day), ZERO, 0
        self._worth += weight(bar)
        self._volume += bar.volume
        return self._test(bar.close, self._volume, self._worth)


class _Swing(Block):
    """Fires as `test` says of the close and the bars since the latest holding the lowest low
    (or, given `high`, the highest high) of the last `n` bars; not before `n` bars are seen."""

    def __init__(self, n: int, high: bool, test: Test) -> None:
        self._bars: deque[tuple[Decimal, Decimal, int]] = deque(maxlen=n)
        self._high, self._test = high, test

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        self._bars.append((-bar.high if self._high else bar.low, weight(bar), bar.volume))
        if len(self._bars) < (self._bars.maxlen or 0):
            return False
        levels = [level for level, _, _ in self._bars]
        since = list(self._bars)[len(levels) - 1 - levels[::-1].index(min(levels)) :]
        worth, volume = sum(w for _, w, _ in since), sum(v for _, _, v in since)
        return self._test(bar.close, volume, worth)


def table(days: Param) -> Mapping[str, Spot]:
    """The family's blocks by name, over the registry's own range of days; each sell reads the
    average its buy was under (his AVWAP_MEAN_REVERT)."""
    swing, off = {"n": days, "pct": _DISTANCE}, {"pct": _DISTANCE}
    return {
        "under_vwap": Spot(Kind.ENTRY, lambda pct: _Since(lambda day: day, under(pct)), off),
        "under_avwap_week": Spot(Kind.ENTRY, lambda pct: _Since(monday, under(pct)), off),
        "under_avwap_low": Spot(Kind.ENTRY, lambda n, pct: _Swing(n, False, under(pct)), swing),
        "under_avwap_high": Spot(Kind.ENTRY, lambda n, pct: _Swing(n, True, under(pct)), swing),
        "back_over_vwap": Spot(Kind.EXIT, lambda: _Since(lambda day: day, back), {}),
        "back_over_avwap_week": Spot(Kind.EXIT, lambda: _Since(monday, back), {}),
        "back_over_avwap_low": Spot(Kind.EXIT, lambda n: _Swing(n, False, back), {"n": days}),
        "back_over_avwap_high": Spot(Kind.EXIT, lambda n: _Swing(n, True, back), {"n": days}),
    }
