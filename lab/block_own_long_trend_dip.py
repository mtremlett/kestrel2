"""block_own_long_trend_dip - our long half of giulomb's reversal (g2127): a buy on a close under
its short plain average while over a rising long one; a sale on a close over the short average and
the close before, or where he turns short. Every average has today's close in; a tie fails."""

from collections import deque
from decimal import Decimal

from desk.store import Bar
from desk.strategy import ZERO
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class _LongTrend(Block):
    """The closes the two parts read: the long average's `n` and the one before them."""

    def __init__(self, n: int, short: int, keep: int) -> None:
        self._n, self._short = n, short
        self._closes: deque[Decimal] = deque(maxlen=max(n + 1, keep))

    def _against(self, days: int) -> Decimal:
        """Today's close against the average of the last `days`: over is positive."""
        closes = list(self._closes)
        return closes[-1] * days - sum(closes[-days:], ZERO)

    def _rise(self) -> Decimal | None:
        """The long average's move since yesterday's, `n` times it; None until both are known."""
        if len(self._closes) != self._closes.maxlen:  # full: every average has its days
            return None
        return self._closes[-1] - self._closes[-self._n - 1]


class DipInRisingTrend(_LongTrend):
    """Fires on a close over a rising `n`-close average and under the `short`-close one."""

    def __init__(self, n: int, short: int) -> None:
        super().__init__(n, short, short)

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._closes.append(bar.close)
        rise = self._rise()
        if rise is None or rise <= 0:
            return False
        return self._against(self._n) > 0 > self._against(self._short)


class OverShortOrTrendGone(_LongTrend):
    """Fires on a close over the `short` average and the close before; or under a falling `n`
    average and over the `turn`-close one."""

    def __init__(self, n: int, short: int, turn: int) -> None:
        super().__init__(n, short, max(short, turn))
        self._turn = turn

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._closes.append(bar.close)
        closes = self._closes
        if (
            len(closes) >= self._short
            and closes[-1] > closes[-2]
            and self._against(self._short) > 0
        ):
            return True
        rise = self._rise()
        if rise is None or rise >= 0:
            return False
        return self._against(self._n) < 0 < self._against(self._turn)


LONG_TREND_DIP_BLOCKS = {
    "dip_in_rising_trend": Spot(
        Kind.ENTRY, DipInRisingTrend, {"n": DAYS_RANGE, "short": DAYS_RANGE}
    ),
    "over_short_or_trend_gone": Spot(
        Kind.EXIT, OverShortOrTrendGone, {"n": DAYS_RANGE, "short": DAYS_RANGE, "turn": DAYS_RANGE}
    ),
}
