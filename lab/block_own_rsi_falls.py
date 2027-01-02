"""block_own_rsi_falls - g3403's two crosses of Wilder's RSI, each on the one RSI every RSI block
shares: a buy on the bar it falls under a level, having stood at or over it the bar before, and a
sell on the bar it climbs over one, having stood at or under it. An RSI is known only once a close
has moved: neither the first bar with one nor any bar before it gives a signal."""

from __future__ import annotations

from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Kind, Param, Spot
from lab.block_oscillators import RsiReader


class RsiPasses(RsiReader):
    """Fires on the bar the `n`-bar RSI passes `pct`: to over it (`up`) or to under it."""

    def __init__(self, n: int, pct: int, up: bool) -> None:
        super().__init__(n)
        self._pct, self._side = pct, 1 if up else -1
        self._was: bool | None = None  #: whether the RSI was past `pct`; None while not known

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        rsi, was = self.rsi.read(bar), self._was
        if rsi is None or not rsi.moves:  # no close has moved yet: not known, never 100
            return False
        self._was = rsi.side(self._pct) == self._side
        return was is False and self._was


_RSI_PASS = {"n": DAYS_RANGE, "pct": Param(int, 1, 99)}
RSI_PASS_BLOCKS = {
    "rsi_falls_under": Spot(Kind.ENTRY, partial(RsiPasses, up=False), _RSI_PASS),
    "rsi_climbs_over": Spot(Kind.EXIT, partial(RsiPasses, up=True), _RSI_PASS),
}
