"""block_own_prior_high - g601's sell, the old house code's: a close over the bar before's high."""

from desk.store import Bar
from lab.block_base import Block, Kind, Spot


class CloseOverPriorHigh(Block):
    """Fires on a close over the high of the bar before; silent on the first bar."""

    _last: Bar | None = None  #: the bar before, none until a bar is seen

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        last, self._last = self._last, bar
        return last is not None and bar.close > last.high


PRIOR_HIGH_BLOCKS = {"close_over_prior_high": Spot(Kind.EXIT, CloseOverPriorHigh, {})}
