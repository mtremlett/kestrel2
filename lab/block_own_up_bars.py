"""block_own_up_bars - Kevin Davey's price pattern 1, long side: among the last `n` days, the
bar's own in, more closed over their open than under it, and the close is under the close `back`
days before. The sale is the other way about: more down days than up and the close over it. A day
closed at its open is neither. Silent until `n` days, and `back` closes before the bar, are
known."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class UpBarsDip(Block):
    """Fires on a dip among mostly up days (the buy), or, `sell`, on the other way about."""

    def __init__(self, n: int, back: int, sell: bool) -> None:
        self._side = -1 if sell else 1
        self._signs: deque[int] = deque(maxlen=n)  #: 1 an up day, -1 a down day, 0 neither
        self._closes: deque[Decimal] = deque(maxlen=back + 1)

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        signs, closes = self._signs, self._closes
        signs.append((bar.close > bar.open) - (bar.close < bar.open))
        closes.append(bar.close)
        if len(signs) != signs.maxlen or len(closes) != closes.maxlen:
            return False
        return self._side * sum(signs) > 0 and self._side * (bar.close - closes[0]) < 0


_COUNTS = {"n": DAYS_RANGE, "back": DAYS_RANGE}
UP_BARS_BLOCKS = {
    "dip_among_up_days": Spot(Kind.ENTRY, partial(UpBarsDip, sell=False), _COUNTS),
    "rise_among_down_days": Spot(Kind.EXIT, partial(UpBarsDip, sell=True), _COUNTS),
}
