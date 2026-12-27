"""block_chaikin - the house Chaikin money flow rule's signal: over the last `n` bars, the sum
of each day's close location times its volume over the sum of volume. A day's close location
is ((close - low) - (high - close)) / (high - low), from -1 at the low to 1 at the high. Fires
when the flow is over `level`. A day whose high equals its low has no location, so no value
is read on any of the `n` days whose window holds one; nor before `n` bars, nor with no
volume. Exact fractions throughout, never rounded."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from fractions import Fraction

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot


class ChaikinMoneyFlowOver(Block):
    """Fires when the `n`-bar money flow, this bar's included, is over `level`."""

    def __init__(self, n: int, level: Decimal) -> None:
        #: per bar: its location times volume (None for a flat day), and its volume
        self._bars: deque[tuple[Fraction | None, int]] = deque(maxlen=n)
        self._level = Fraction(level)

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        span = bar.high - bar.low
        flow = (
            Fraction((bar.close - bar.low) - (bar.high - bar.close)) / Fraction(span) * bar.volume
            if span
            else None
        )
        self._bars.append((flow, bar.volume))
        flows = [f for f, _ in self._bars]
        volume = sum(v for _, v in self._bars)
        if len(flows) < (self._bars.maxlen or 0) or None in flows or volume <= 0:
            return False
        return sum(f for f in flows if f is not None) > self._level * volume


CHAIKIN_BLOCKS = {
    "chaikin_money_flow_over": Spot(
        Kind.ENTRY, ChaikinMoneyFlowOver, {"n": DAYS_RANGE, "level": Param(Decimal, 0, 1)}
    ),
}
