"""block_own_quiet_third_fall - a third down day on the least volume (g2239's page): a buy when
the close is under the one before for exactly the third day running and today's volume is under
that of each of the `n` - 1 days before. A level close is no fall. Nothing is bought before `n`
days are seen, or with a day of no volume among them."""

from collections import deque
from decimal import Decimal
from itertools import pairwise

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot

PAGE_FALLS = 3  #: the page's down days, exactly


class ThirdFallOnLeastVolume(Block):
    """Fires on the third fall running when its volume is the least in `n` days."""

    def __init__(self, n: int) -> None:
        self._volumes: deque[int] = deque(maxlen=n)
        self._closes: deque[Decimal] = deque(maxlen=PAGE_FALLS + 2)  #: one before the falls' start

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._closes.append(bar.close)
        self._volumes.append(bar.volume)
        full = len(self._volumes) == self._volumes.maxlen
        if not full or len(self._closes) < PAGE_FALLS + 2 or not all(self._volumes):
            return False
        fell = [now < was for was, now in pairwise(self._closes)]
        least = all(bar.volume < earlier for earlier in list(self._volumes)[:-1])
        return least and fell == [False] + [True] * PAGE_FALLS


QUIET_THIRD_FALL_BLOCKS = {
    "third_fall_on_least_volume": Spot(Kind.ENTRY, ThirdFallOnLeastVolume, {"n": DAYS_RANGE}),
}
