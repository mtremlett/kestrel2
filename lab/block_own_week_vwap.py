"""block_own_week_vwap - g735's buy, the old house code's: the first day that closes more than
`pct` per cent under the week's volume-weighted average price (`lab.block_vwap`'s own), the day
before, whichever week it was in, not being one."""

from decimal import Decimal

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot
from lab.block_vwap import table

_DIP = table(DAYS_RANGE)["under_avwap_week"]  #: every day under, the one sum of the average


class FirstCloseUnderWeekAverage(Block):
    """Fires on a day under the week's average by `pct` per cent that follows one not under."""

    def __init__(self, pct: Decimal) -> None:
        self._under, self._was = _DIP.make(pct), False

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        was, self._was = self._was, self._under.see(bar, holding)
        return self._was and not was


WEEK_VWAP_BLOCKS = {
    "first_close_under_week_average": Spot(Kind.ENTRY, FirstCloseUnderWeekAverage, _DIP.params)
}
