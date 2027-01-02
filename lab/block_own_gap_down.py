"""block_own_gap_down - our form of thinkorswim's GapDownSE, never the author's rule: fires at a
close when that day's high is under the low of the day before. Silent on the first bar, which
has no day before it, and never while held. Exact decimals, never rounded."""

from __future__ import annotations

from decimal import Decimal

from desk.store import Bar
from lab.block_base import Block, Kind, Spot


class HighUnderLastLow(Block):
    """Fires on a day that trades wholly under the day before it."""

    def __init__(self) -> None:
        self._low: Decimal | None = None  #: the last day's low, none before the first

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        fired = not holding and self._low is not None and bar.high < self._low
        self._low = bar.low
        return fired


GAP_DOWN_BLOCKS = {"high_under_last_low": Spot(Kind.ENTRY, HighUnderLastLow, {})}
