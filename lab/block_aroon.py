"""block_aroon - the house Aroon cross (page g426): the up line is how recent the highest high
of the last n+1 bars is, the down line the lowest low's; a tie goes to the later day."""

from __future__ import annotations

from collections import deque
from decimal import Decimal

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class _AroonCross(Block):
    """Fires on the bar where one line first passes the other (it was seen not past it before)."""

    def __init__(self, n: int, up_over: bool) -> None:
        self._bars: deque[Bar] = deque(maxlen=n + 1)
        self._n = n
        self._up_over = up_over
        self._was_over: bool | None = None

    def _lines(self) -> tuple[Decimal, Decimal]:
        highs = [b.high for b in self._bars]
        lows = [b.low for b in self._bars]
        since_high = len(highs) - 1 - max(i for i, h in enumerate(highs) if h == max(highs))
        since_low = len(lows) - 1 - max(i for i, v in enumerate(lows) if v == min(lows))
        return (
            Decimal(100 * (self._n - since_high)) / self._n,
            Decimal(100 * (self._n - since_low)) / self._n,
        )

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether its line has just crossed over the other
        (a buy only when not held, a sell only when held)."""
        self._bars.append(bar)
        if len(self._bars) <= self._n:
            return False
        up, down = self._lines()
        over = up > down if self._up_over else down > up
        fired = over and self._was_over is False
        self._was_over = over
        return fired and holding is not self._up_over


def _up(n: int) -> Block:
    return _AroonCross(n, True)


def _down(n: int) -> Block:
    return _AroonCross(n, False)


AROON_BLOCKS = {
    "aroon_up_cross": Spot(Kind.ENTRY, _up, {"n": DAYS_RANGE}),
    "aroon_down_cross": Spot(Kind.EXIT, _down, {"n": DAYS_RANGE}),
}
