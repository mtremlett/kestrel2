"""block_own_strong_friday - our form of Gary Smith's strong Friday (g2207's page): a buy at the
close of a Friday up `pct` per cent or more on the session before, that much exactly counting, and
a sale at the next close held. With no session before, or no Friday session, nothing is bought."""

from decimal import Decimal

from desk.store import Bar
from lab.block_base import Block, Kind, Param, Spot

FRIDAY = 4  #: `date.weekday`'s number for it


class StrongFridayClose(Block):
    """Fires on a Friday's close at least `pct` per cent over the close before; never first."""

    def __init__(self, pct: Decimal) -> None:
        self._times = 100 + pct  #: the close, in hundredths of the one before, it must reach
        self._last: Decimal | None = None  #: the close before this bar's

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        last, self._last = self._last, bar.close
        if last is None or bar.day.weekday() != FRIDAY:
            return False
        return bar.close * 100 >= last * self._times


class HeldOneClose(Block):
    """Fires at the first close shown while held: the one after the buy."""

    def see(self, _bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        return holding


STRONG_FRIDAY_BLOCKS = {
    "strong_friday_close": Spot(
        Kind.ENTRY, StrongFridayClose, {"pct": Param(Decimal, Decimal("0.1"), 20)}
    ),
    "held_one_close": Spot(Kind.EXIT, HeldOneClose, {}),
}
