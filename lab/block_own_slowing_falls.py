"""block_own_slowing_falls - our form of Hanna's slowing rate of decline (g2164): three closes
down, each fall in per cent smaller than the one before, under the plain average of the last `n`
closes, today's in. A tie fails."""

from collections import deque
from decimal import Decimal

from desk.store import Bar
from desk.strategy import ZERO
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class SlowingFallsUnderAverage(Block):
    """Fires on three smaller falls ending under the `n`-close average; silent till both are known.
    Falls are compared by cross products, so exact decimals are never rounded."""

    def __init__(self, n: int) -> None:
        self._n = n
        self._closes: deque[Decimal] = deque(maxlen=max(n, 4))  #: three falls need four closes

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._closes.append(bar.close)
        if len(self._closes) != self._closes.maxlen:
            return False
        closes = list(self._closes)
        first, second, third, today = closes[-4:]
        return (
            today < third
            and today * second > third * third  # today's fall under yesterday's
            and third * first > second * second  # yesterday's under the day before's
            and today * self._n < sum(closes[-self._n :], ZERO)
        )


SLOWING_FALLS_BLOCKS = {
    "slowing_falls_under_average": Spot(Kind.ENTRY, SlowingFallsUnderAverage, {"n": DAYS_RANGE}),
}
