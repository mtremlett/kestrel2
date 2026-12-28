"""block_own_bull_bear - the filter of Lunde and Timmermann as Kole and van Dijk print it (g205):
a rise of `up` per cent over the last trough turns the market bull, a fall of `down` per cent under
the last peak turns it bear. The first close is both marks; a close over the high mark lifts it,
one under the low mark lowers it; three lifts first start a bull market, three lowerings a bear one.
Silent until then. Exact decimals, never rounded."""

from __future__ import annotations

from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import Block, Kind, Param, Spot


class BullBear(Block):
    """Fires while the filter calls the market bull (the buy) or bear (the sell)."""

    def __init__(self, up: int, down: int, bear: bool) -> None:
        self._rise, self._fall = 1 + Decimal(up) / 100, 1 - Decimal(down) / 100
        self._bear, self._moves = bear, [0, 0]  #: the lifts and the lowerings so far
        self._bull: bool | None = None  #: not known until three moves one way
        self._marks: list[Decimal] = []  #: the high and low marks; then the peak or trough alone

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        close, marks = bar.close, self._marks
        if self._bull is None:
            marks[:] = marks or [close, close]
            side = 0 if close > marks[0] else 1 if close < marks[1] else None
            if side is not None:
                marks[side], self._moves[side] = close, self._moves[side] + 1
                if self._moves[side] == 3:
                    self._bull, marks[:] = side == 0, [close]
        elif close < self._fall * marks[0] if self._bull else close > self._rise * marks[0]:
            self._bull, marks[0] = not self._bull, close
        else:
            marks[0] = max(marks[0], close) if self._bull else min(marks[0], close)
        return self._bull is not None and self._bull != self._bear


_PCTS = {"up": Param(int, 1, 100), "down": Param(int, 1, 99)}  #: the rise and the fall, per cent
BULL_BEAR_BLOCKS = {
    "bull_by_filter": Spot(Kind.ENTRY, partial(BullBear, bear=False), _PCTS),
    "bear_by_filter": Spot(Kind.EXIT, partial(BullBear, bear=True), _PCTS),
}
