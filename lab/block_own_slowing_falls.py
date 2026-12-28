"""block_own_slowing_falls - our form of Rob Hanna's slowing rate of decline (g2164): fires at the
third lower close in a row, each fall in per cent smaller than the one before it, under the plain
average of the last `n` closes, today's in. A tie fails, and it is silent until `n` closes are
seen."""

from __future__ import annotations

from collections import deque
from decimal import Decimal

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class SlowingFalls(Block):
    """Fires on three smaller falls in a row that end under the `n`-close average."""

    def __init__(self, n: int) -> None:
        self._closes: deque[Decimal] = deque(maxlen=n)
        self._four: deque[Decimal] = deque(maxlen=4)  #: the closes of the three falls

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._closes.append(bar.close)
        self._four.append(bar.close)
        if len(self._closes) != self._closes.maxlen or len(self._four) != 4:
            return False
        a, b, c, d = self._four
        # a smaller fall leaves more of the close before: c / b > b / a, multiplied out, exact
        slowing = d < c < b < a and c * a > b * b and d * b > c * c
        return slowing and bar.close * len(self._closes) < sum(self._closes)


SLOWING_FALLS_BLOCKS = {
    "slowing_falls_under_average": Spot(Kind.ENTRY, SlowingFalls, {"n": DAYS_RANGE}),
}
