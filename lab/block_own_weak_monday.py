"""block_own_weak_monday - SPY's 200-day trend with weak Mondays under it (the page
trend/sp500_trend200_monday.md), on a US line, whose week the desk's New York calendar ends.

Buy: a close over the simple average of the last `n` closes, that one in; or a Monday close under
it and under the low of the Friday three days before. Sell: held and closed under the average, a
holding that has had a close over it (the buying close counted) at once, any other at the close of
the week's last session. A level close does neither; nothing is bought before `n` closes."""

from collections import deque
from datetime import date, timedelta
from decimal import Decimal

from desk import venues
from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot

MONDAY, FRIDAY = 0, 4  #: `date.weekday`'s numbers for them


class _Average(Block):
    """The side of the last `n` closes' simple average each close is on."""

    def __init__(self, n: int) -> None:
        self._closes: deque[Decimal] = deque(maxlen=n)

    def _side(self, close: Decimal) -> int | None:
        """1 over the average, -1 under it, 0 level; None while fewer than `n` closes are known."""
        self._closes.append(close)
        if len(self._closes) != self._closes.maxlen:
            return None
        gap = close * len(self._closes) - sum(self._closes)
        return (gap > 0) - (gap < 0)


class TrendOrWeakMonday(_Average):
    """Fires on a close over the average, or on a weak Monday's close under it."""

    def __init__(self, n: int) -> None:
        super().__init__(n)
        self._friday: tuple[date, Decimal] | None = None  #: the last Friday seen and its low

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        side, friday = self._side(bar.close), self._friday
        if bar.day.weekday() == FRIDAY:
            self._friday = (bar.day, bar.low)
        if side != -1:
            return side == 1
        if bar.day.weekday() != MONDAY or friday is None:
            return False
        return bar.day - friday[0] == timedelta(3) and bar.close < friday[1]


class UnderAfterTrendOrWeekEnd(_Average):
    """Fires, held, on a close under the average: at once where the holding has had a close over
    it, else only at the week's last session."""

    def __init__(self, n: int) -> None:
        super().__init__(n)
        self._trend = False  #: whether a close since the buy's, that one in, was over

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        side = self._side(bar.close)
        self._trend = side == 1 or (holding and self._trend)
        if not holding or side != -1:
            return False
        rest = bar.day + timedelta(FRIDAY - bar.day.weekday())
        return self._trend or not venues.sessions("US", bar.day + timedelta(1), rest)


WEAK_MONDAY_BLOCKS = {
    "trend_or_weak_monday": Spot(Kind.ENTRY, TrendOrWeakMonday, {"n": DAYS_RANGE}),
    "under_after_trend_or_week_end": Spot(Kind.EXIT, UnderAfterTrendOrWeekEnd, {"n": DAYS_RANGE}),
}
