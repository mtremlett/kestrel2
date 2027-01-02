"""block_own_over_band - Kaufman's buy over a Bollinger band: a close over the `n`-bar average of
the closes by more than `z` population standard deviations of them, today's close in both. The
sum is `ZScore`'s, which is registered elsewhere as an exit only."""

from __future__ import annotations

from functools import partial

from lab import block_oscillators
from lab.block_base import Kind, Spot

#: the module is imported, never its table: a table named here would be read as this file's own
OVER_BAND_BLOCKS = {
    "close_over_upper_band": Spot(
        Kind.ENTRY,
        partial(block_oscillators.ZScore, over=True),
        block_oscillators.OSCILLATOR_BLOCKS["zscore_over"].params,
    )
}
