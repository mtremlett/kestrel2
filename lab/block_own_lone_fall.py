"""block_own_lone_fall - a lone sharp fall (g725's page): a buy on a close `pct` per cent or more
under the close before, that much exactly counting, when the last signal was more than `wait`
sessions back or there was none. A fall inside the wait is no signal and starts no new one. With
no close before, nothing is bought."""

from decimal import Decimal

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot


class LoneFall(Block):
    """Fires on a fall of `pct` per cent with no signal in the `wait` sessions before."""

    def __init__(self, wait: int, pct: Decimal) -> None:
        self._wait = wait
        self._times = 100 - pct  #: the close, in hundredths of the one before, it must not top
        self._last: Decimal | None = None  #: the close before this bar's
        self._since: int | None = None  #: sessions since the last signal; none before the first

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        last, self._last = self._last, bar.close
        if self._since is not None:
            self._since += 1
        waiting = self._since is not None and self._since <= self._wait
        if last is None or waiting or bar.close * 100 > last * self._times:
            return False
        self._since = 0
        return True


LONE_FALL_BLOCKS = {
    "lone_fall": Spot(
        Kind.ENTRY, LoneFall, {"wait": DAYS_RANGE, "pct": Param(Decimal, Decimal("0.1"), 20)}
    ),
}
