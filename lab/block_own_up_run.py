"""block_own_up_run - Rob Hanna's runs of up closes (his pages of 18 August 2008 and 11 August
2020): fires at the close that makes exactly the `n`th up close in a row after one that was not
up. An equal close is not up, and a longer run is no new one. Silent until a close known not to
be up is seen, so the first bar, with nothing before it, starts no run; never while held."""

from __future__ import annotations

from decimal import Decimal

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class UpRunJustMade(Block):
    """Fires on the `n`th up close in a row after a close that was not up."""

    def __init__(self, n: int) -> None:
        self._n = n
        self._last: Decimal | None = None  #: the close before this bar's
        self._run: int | None = None  #: up closes since one not up; none before one is seen

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        last, self._last = self._last, bar.close
        if last is None:
            return False
        if bar.close <= last:
            self._run = 0
        elif self._run is not None:
            self._run += 1
        return self._run == self._n and not holding


UP_RUN_BLOCKS = {
    "up_run_just_made": Spot(Kind.ENTRY, UpRunJustMade, {"n": DAYS_RANGE}),
}
