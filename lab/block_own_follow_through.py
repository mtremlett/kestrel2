"""block_own_follow_through - our form of the follow-through day (g2068): a close `fall` per
cent or more under the highest close of the last `n`, its own in, marks a decline, and its
lowest close is the low; a lower close is a new low and starts the count again, and a close at
the `n`-day high ends the decline. Day 1 is the first up close after the low. On days `first`
to `last` a close up `gain` per cent or more on more volume than the day before buys, once a
low; held, a close under the low that bought sells. The sell side's low is the lowest close
since the last `n`-day high, which is that same low. Finished closes, exact decimals."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot


class FollowThrough(Block):
    """Fires on the follow-through close (or, `sell`, held, on a close under its low)."""

    def __init__(
        self, n: int, fall: int, first: int, last: int, gain: int, sell: bool = False
    ) -> None:
        self._closes: deque[Decimal] = deque(maxlen=n)
        self._under, self._up = Decimal(100 - fall) / 100, Decimal(100 + gain) / 100
        self._first, self._last, self._sell = first, last, sell
        self._low: Decimal | None = None  #: the decline's lowest close, None out of one
        self._day = 0  #: the rally's day, 0 before its first up close
        self._spent = False  #: the low has bought once
        self._before: Bar | None = None
        self._floor: Decimal | None = None  #: held: the low a close under sells at

    def _counted(self, bar: Bar, before: Bar) -> None:
        """The decline and the rally's day after this close."""
        high = max(self._closes)
        if bar.close >= high:
            self._low = None
        elif (
            self._low is None
            and bar.close <= self._under * high
            or (self._low is not None and bar.close < self._low)
        ):
            self._low, self._day, self._spent = bar.close, 0, False
        elif self._low is not None and (self._day or bar.close > before.close):
            self._day += 1

    def _bought(self, bar: Bar, holding: bool) -> bool:
        """Whether the bar is a follow-through day of an unspent low."""
        before = self._before
        if before is None:
            return False
        self._counted(bar, before)
        if (
            holding
            or self._low is None
            or self._spent
            or not self._first <= self._day <= self._last
            or bar.close < self._up * before.close
            or bar.volume <= before.volume
        ):
            return False
        self._spent = True
        return True

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        sells = holding and self._floor is not None and bar.close < self._floor
        self._closes.append(bar.close)
        bought = self._bought(bar, holding)
        if not holding:
            self._floor = self._low
        self._before = bar
        return sells if self._sell else bought


_PARAMS = {
    "n": DAYS_RANGE,
    "fall": Param(int, 1, 50),
    "first": Param(int, 1, 20),
    "last": Param(int, 1, 40),
    "gain": Param(int, 1, 10),
}
FOLLOW_THROUGH_BLOCKS = {
    "follow_through_day": Spot(Kind.ENTRY, FollowThrough, _PARAMS),
    "close_under_rally_low": Spot(
        Kind.EXIT,
        partial(FollowThrough, fall=0, first=1, last=1, gain=0, sell=True),
        {"n": DAYS_RANGE},
    ),
}
