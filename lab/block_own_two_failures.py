"""block_own_two_failures - a failure of bulls, then one of bears (g2155's page): a buy when
yesterday's high was over the high of the day before yet it closed under that day's close, today's
low is under yesterday's low yet today closed over yesterday's close, and today's close is under
the plain average of the last `n` closes, today's in. A tie fails any of them. Nothing is bought
before three days and `n` closes are seen."""

from collections import deque
from decimal import Decimal

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot

PATTERN_DAYS = 3  #: the day before yesterday, yesterday and today


class BullFailureThenBearFailure(Block):
    """Fires on a failed new low after a failed new high, under the `n`-day average."""

    def __init__(self, n: int) -> None:
        self._closes: deque[Decimal] = deque(maxlen=n)
        self._days: deque[Bar] = deque(maxlen=PATTERN_DAYS)

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._closes.append(bar.close)
        self._days.append(bar)
        if len(self._days) < PATTERN_DAYS or len(self._closes) != self._closes.maxlen:
            return False
        before, bull, bear = self._days
        bulls_failed = bull.high > before.high and bull.close < before.close
        bears_failed = bear.low < bull.low and bear.close > bull.close
        under = bear.close * len(self._closes) < sum(self._closes)
        return bulls_failed and bears_failed and under


TWO_FAILURES_BLOCKS = {
    "bull_failure_then_bear_failure": Spot(
        Kind.ENTRY, BullFailureThenBearFailure, {"n": DAYS_RANGE}
    ),
}
