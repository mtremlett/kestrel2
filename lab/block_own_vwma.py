"""block_own_vwma - the volume-weighted average crossing the plain one (g1373): W is the sum of
close x volume over the last `n` bars, today's in, over their volume; S the plain mean of the last
`slow` closes. The buy fires on the bar W, at or under S the bar before, is over S; the sell on the
bar W, at or over S the bar before, is under S. A gap under a billionth is equal. Silent until
`slow` bars are seen, and a bar whose `n` have no volume gives no reading. Exact decimals."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot

EQUAL = Decimal("0.000000001")  #: a gap this small or smaller is no gap


class VwmaCross(Block):
    """Fires on the bar the `n`-bar volume-weighted average crosses the `slow`-bar plain one."""

    def __init__(self, n: int, slow: int, down: bool = False) -> None:
        self._weighted: deque[tuple[Decimal, int]] = deque(maxlen=n)
        self._closes: deque[Decimal] = deque(maxlen=slow)
        self._down = down
        self._before: Decimal | None = None  #: W less S the bar before, None with no reading

    def _gap(self) -> Decimal | None:
        """W less S now, or None before `slow` bars or with no volume in the `n`."""
        volume = sum((v for _, v in self._weighted), 0)
        if len(self._closes) < (self._closes.maxlen or 0) or not volume:
            return None
        weighted = sum((w for w, _ in self._weighted), Decimal(0))
        return weighted / volume - sum(self._closes, Decimal(0)) / len(self._closes)

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the cross happens on it."""
        self._weighted.append((bar.close * bar.volume, bar.volume))
        self._closes.append(bar.close)
        gap = self._gap()
        before, self._before = self._before, gap
        if gap is None or before is None:
            return False
        return gap < -EQUAL and before >= -EQUAL if self._down else gap > EQUAL and before <= EQUAL


_N_SLOW = {"n": DAYS_RANGE, "slow": DAYS_RANGE}
VWMA_BLOCKS = {
    "vwma_crosses_over_average": Spot(Kind.ENTRY, VwmaCross, _N_SLOW),
    "vwma_crosses_under_average": Spot(Kind.EXIT, partial(VwmaCross, down=True), _N_SLOW),
}
