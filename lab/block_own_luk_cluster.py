"""block_own_luk_cluster - the desk's reading of a setup after Martin Luk, not Luk's own rule: a
buy on a day that dips under three exponential averages standing together and closes back over
them, the shortest turning up; a sale on a close under the shortest, or under the low of the day
that gave the buy. Selling a third into strength and sizing by risk are left out."""

from __future__ import annotations

from collections import deque
from decimal import Decimal

from desk.store import Bar
from desk.strategy import ZERO, _Exponential
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot


class BackOverCluster(Block):
    """Fires when the highest and lowest of the three averages are no further apart than the
    mean high less low of `days` bars, the `short` one has just turned up, the low is under the
    highest and the close over it, and the low no more than `pct` per cent under the close."""

    def __init__(self, short: int, mid: int, long: int, days: int, pct: int) -> None:
        self._averages = (_Exponential(short), _Exponential(mid), _Exponential(long))
        self._spreads: deque[Decimal] = deque(maxlen=days)
        self._short: deque[Decimal | None] = deque([None] * 3, maxlen=3)
        self._days, self._pct = days, pct

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        del holding
        three = [average.add(bar.close) for average in self._averages]
        self._short.append(three[0])
        self._spreads.append(bar.high - bar.low)
        known = [value for value in three if value is not None]
        before, last, now = self._short
        if len(known) < 3 or len(self._spreads) < self._days:
            return False
        if before is None or last is None or now is None or not now > last <= before:
            return False
        top = max(known)
        near = top - min(known) <= sum(self._spreads, ZERO) / self._days
        shallow = 100 * (bar.close - bar.low) <= self._pct * bar.close
        return near and shallow and bar.low < top < bar.close


class UnderShortOrBuyDayLow(Block):
    """Fires, while held, on a close under the `short` exponential average or under the low of
    the day whose close gave the buy: the last bar seen before the first one held."""

    def __init__(self, short: int) -> None:
        self._average = _Exponential(short)
        self._last, self._floor, self._held = ZERO, ZERO, False

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        average = self._average.add(bar.close)
        if holding and not self._held:
            self._floor = self._last
        self._held, self._last = holding, bar.low
        under = average is not None and bar.close < average
        return holding and (under or bar.close < self._floor)


LUK_CLUSTER_BLOCKS = {
    "back_over_ema_cluster": Spot(
        Kind.ENTRY,
        BackOverCluster,
        {
            "short": DAYS_RANGE,
            "mid": DAYS_RANGE,
            "long": DAYS_RANGE,
            "days": DAYS_RANGE,
            "pct": Param(int, 1, 99),
        },
    ),
    "close_under_ema_or_buy_day_low": Spot(Kind.EXIT, UnderShortOrBuyDayLow, {"short": DAYS_RANGE}),
}
