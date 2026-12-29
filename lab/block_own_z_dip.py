"""block_own_z_dip - the old house code's dip buy (g616): a buy on the bar whose close is first
under its `n`-bar average by more than `z` population standard deviations, today's in, the bar
before having had a score at or over minus `z`. A flat window has no score, and neither it nor
the bar after it buys."""

from __future__ import annotations

from decimal import Decimal

from desk.store import Bar
from lab import block_oscillators
from lab.block_base import Kind, Spot


class ZScoreFalls(block_oscillators.ZScore):
    """Fires on the bar the `n`-bar z-score falls under minus `z`."""

    def __init__(self, n: int, z: Decimal) -> None:
        super().__init__(n, z, over=False)
        self._was: bool | None = None  #: whether it was under; None while there is no score

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        under = super().see(bar, holding)
        scored = len(self._values) == self._values.maxlen and len(set(self._values)) > 1
        was, self._was = self._was, under if scored else None
        return was is False and under


#: the module is imported, never its table: a table named here would be read as this file's own
Z_DIP_BLOCKS = {
    "zscore_falls_under": Spot(
        Kind.ENTRY, ZScoreFalls, block_oscillators.OSCILLATOR_BLOCKS["zscore_under"].params
    )
}
