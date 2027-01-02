"""block_own_deep_fall - the two parts of the sp500_drawdown20_recover200 row (RB-1153): a sale
on a close `pct` per cent or more under the highest close since the buy, the buying close counted,
and a buy on the first close shown or on one that is at least the `days`-th running strictly over
the `n`-close average, today's in, held or not. Exact decimals, never rounded."""

from __future__ import annotations

from collections import deque
from decimal import Decimal

from desk.store import Bar
from desk.strategy import ZERO
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot


class FirstCloseOrRunOverAverage(Block):
    """Fires on the first close, and where `days` closes or more running are over the average."""

    def __init__(self, n: int, days: int) -> None:
        self._closes: deque[Decimal] = deque(maxlen=n)
        self._days, self._run, self._first = days, 0, True

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        closes = self._closes
        closes.append(bar.close)
        over = len(closes) == closes.maxlen and bar.close * len(closes) > sum(closes, ZERO)
        self._run = self._run + 1 if over else 0
        first, self._first = self._first, False
        return first or self._run >= self._days


class FallFromCloseSinceBuy(Block):
    """Fires on a close `pct` per cent or more under the highest close since the buy."""

    def __init__(self, pct: int) -> None:
        self._share = Decimal(100 - pct) / 100
        self._peak = ZERO

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires. Out of the market the close shown is the
        one a buy would be made at, so it is where the next high starts."""
        self._peak = max(self._peak, bar.close) if holding else bar.close
        return bar.close <= self._share * self._peak


DEEP_FALL_BLOCKS = {
    "first_close_or_run_over_average": Spot(
        Kind.ENTRY, FirstCloseOrRunOverAverage, {"n": DAYS_RANGE, "days": DAYS_RANGE}
    ),
    "close_fall_since_buy": Spot(Kind.EXIT, FallFromCloseSinceBuy, {"pct": Param(int, 1, 50)}),
}
