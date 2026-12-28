"""block_own_wide_then_narrow - our form of Hanna's narrow day after a wide one (g2163), on
finished bars: a day's range is its high less its low, and a tie fails."""

from collections import deque

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class NarrowAfterWideDown(Block):
    """Fires on a range under each of the `n` before, the day before closing down on a range over
    each of its own `n` before; silent till n + 2 bars."""

    def __init__(self, n: int) -> None:
        self._bars: deque[Bar] = deque(maxlen=n + 2)  #: the last is today's

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._bars.append(bar)
        if len(self._bars) != self._bars.maxlen:
            return False
        bars = list(self._bars)
        ranges = [b.high - b.low for b in bars]
        return (
            bars[-2].close < bars[-3].close
            and ranges[-2] > max(ranges[:-2])
            and ranges[-1] < min(ranges[1:-1])
        )


WIDE_THEN_NARROW_BLOCKS = {
    "narrow_after_wide_down": Spot(Kind.ENTRY, NarrowAfterWideDown, {"n": DAYS_RANGE}),
}
