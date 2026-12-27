"""block_resting - his walked stops (`lab.block_stops`) as orders resting at the broker: a day
whose LOW reaches the level sells inside that day, where the others wait for a close under it.

The levels are the walked stops' own, set from the bar decided on and moved only at a close, so a
level raised by a day rests from the next day. The day of the buy counts: the buy is at its open and
the rest of the day comes after. `level` is what rests after the bar last seen, and out of the
market what would rest for a buy decided on it: `lab.rung` prices the sale there, at the worse of
the level and the open, and buys nothing that opens at or under it. No buy is made while the level
is unknown or not under the close.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from desk.store import Bar
from lab.block_base import Kind, Spot
from lab.block_stops import WALKED_STOPS, AtrRatchet, FixedStop, SupportTrail, _Walked


class Resting(_Walked):
    """A walked stop asked of each day's low at the level resting since the close before."""

    @property
    def level(self) -> Decimal | None:
        """The level resting from the bar last seen, or a buy's decided on it; None if unknown."""
        if self._level is None and self._bought is not None:
            return self.start(self._bought)
        return self._level

    @property
    def ready(self) -> bool:
        """Whether a stop can rest under the close a buy is decided on."""
        level = self.level
        return level is not None and self._bought is not None and level < self._bought.close

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether its low reached the level resting before it."""
        self._level = self.level if holding else None
        self._bought = None if holding else bar
        fires = self._level is not None and bar.low <= self._level
        self.take(bar)
        if self._level is not None:
            self._level = self.walk(bar, self._level)
        return fires


class RestingFixed(Resting, FixedStop):
    """Rests at the buying close less `pct` per cent, never moved."""


class RestingSupport(Resting, SupportTrail):
    """Rests at the lowest low of the last `n` bars less `pct` per cent, never lowered."""


class RestingAtr(Resting, AtrRatchet):
    """Rests at the buying close less `k` ATRs, stepped up as the ratchet is; a `step` of 0 never
    moves it."""


#: The resting stops by name, for `lab.blocks.BLOCKS`; a row naming one is priced by its level.
RESTING_STOPS: Mapping[str, Spot] = {
    "resting_fixed": Spot(Kind.STOP, RestingFixed, WALKED_STOPS["fixed_stop"].params),
    "resting_support": Spot(Kind.STOP, RestingSupport, WALKED_STOPS["support_trail"].params),
    "resting_atr": Spot(Kind.STOP, RestingAtr, WALKED_STOPS["atr_ratchet"].params),
}
