"""block_own_smash_day - our form of g1438's Smash Day B, read on finished bars."""

from collections import deque
from decimal import Decimal

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class CloseOverSmashDay(Block):
    """Fires on a close over the high of a smash day the day before; silent till n + 2 bars."""

    def __init__(self, n: int) -> None:
        self._bars: deque[Bar] = deque(maxlen=n + 2)  #: from `n` before the smash day to today

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        bars = self._bars
        bars.append(bar)
        full = len(bars) == bars.maxlen
        return full and bars[-3].low > bars[-2].close > bars[0].close and bar.close > bars[-2].high


class CloseUnderBuyingLows(Block):
    """Fires, held, on a close under the lower low of the first day held and the day before it."""

    def __init__(self) -> None:
        self._lows: deque[Decimal] = deque(maxlen=2)  #: the day before's low and today's
        self._floor: Decimal | None = None  #: the lower of the two, none while not held

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._lows.append(bar.low)
        if not holding:
            self._floor = None
        elif self._floor is None:
            self._floor = min(self._lows)
        return self._floor is not None and bar.close < self._floor


SMASH_DAY_BLOCKS = {
    "close_over_smash_day": Spot(Kind.ENTRY, CloseOverSmashDay, {"n": DAYS_RANGE}),
    "close_under_buying_lows": Spot(Kind.EXIT, CloseUnderBuyingLows, {}),
}
