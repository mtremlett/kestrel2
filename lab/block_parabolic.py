"""block_parabolic - Wilder's parabolic stop-and-reverse, the trend family's stop that moves
toward each new extreme, as the page's code draws it (g3322); in a file of its own, its own
table spread into the trend family's, so a row naming it is frozen under this file and the
engine alone."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from desk.store import Bar
from desk.strategy import ZERO
from lab.block_base import Block, Kind, Param, Spot

_PACE = Param(Decimal, ZERO, 100)  #: a step in per cent of the gap: the page's 2, at most 20


class _Parabolic(Block):
    """Wilder's parabolic stop-and-reverse as the page's code draws it: day 2 sets the trend by
    its close against day 1's, the stop day 1's high (a rise) or low (a fall), the extreme day 2's
    own; each later day the stop moves `start` per cent, growing by `step` on a new extreme to
    at most `most`, of its gap to the extreme, tomorrow's never inside today's or yesterday's range.
    A day reaching the stop turns the trend: the stop shown is the old extreme, the step `start`.
    Fires while the stop shown is under the close (`under`) or over it; not on day 1."""

    def __init__(self, start: Decimal, step: Decimal, most: Decimal, under: bool) -> None:
        self._start, self._step, self._most = (x / 100 for x in (start, step, most))
        self._under, self._bars = under, list[Bar]()
        self._rise, self._stop, self._pace = False, ZERO, self._start
        self._extreme: Decimal | None = None  #: None until day 2 sets the trend

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._bars = [*self._bars[-1:], bar]
        if len(self._bars) == 1:
            return False
        if self._extreme is None:
            self._rise = bar.close > self._bars[0].close
            self._stop = self._bars[0].high if self._rise else self._bars[0].low
            self._extreme = bar.high if self._rise else bar.low
        elif (bar.low < self._stop) if self._rise else (bar.high > self._stop):
            self._rise, self._stop, self._pace = not self._rise, self._extreme, self._start
            self._extreme = bar.high if self._rise else bar.low
        elif bar.high > self._extreme if self._rise else bar.low < self._extreme:
            self._extreme = bar.high if self._rise else bar.low
            self._pace = min(self._pace + self._step, self._most)
        shown = self._stop
        moved = shown + self._pace * (self._extreme - shown)
        lows, highs = (b.low for b in self._bars), (b.high for b in self._bars)
        self._stop = min(moved, *lows) if self._rise else max(moved, *highs)
        return shown < bar.close if self._under else shown > bar.close


class PsarUnderClose(_Parabolic):
    """Fires while the parabolic stop shown is under the close: the rise the page buys."""

    def __init__(self, start: Decimal, step: Decimal, most: Decimal) -> None:
        super().__init__(start, step, most, under=True)


class PsarOverClose(_Parabolic):
    """Fires while the parabolic stop shown is over the close: the fall the page sells."""

    def __init__(self, start: Decimal, step: Decimal, most: Decimal) -> None:
        super().__init__(start, step, most, under=False)


_PSAR = {"start": _PACE, "step": _PACE, "most": _PACE}
PARABOLIC_BLOCKS: Mapping[str, Spot] = {
    "psar_under_close": Spot(Kind.ENTRY, PsarUnderClose, _PSAR),
    "psar_over_close": Spot(Kind.EXIT, PsarOverClose, _PSAR),
}
