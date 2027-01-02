"""block_own_volume_macd - Kaufman's volume-weighted MACD, PDF page 535: each average is the sum
of close times volume over its days over the sum of volume of the same days, the line the `fast`
one less the `slow` one. The signal line begins as the plain mean of the first `signal` lines, then
moves two over days plus one of the way to each new one (0.20 at 9), as the desk's MACD does. A buy
as the line crosses over its signal, a sale as it crosses under. A gap under a billionth is equal,
equal has not crossed, and one already over, or under, when both are first known is no crossing.
Days with no volume at all in an average give no reading, and the last side is kept."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from desk.strategy_parts import _Exponential
from lab.block_base import DAYS_RANGE, Block, Kind, Spot

TIE = Decimal("0.000000001")  #: a gap smaller than this either way is equal


def _weighted(days: deque[tuple[Decimal, Decimal]]) -> Decimal | None:
    """The volume-weighted average close, None till the days are full or if none has volume."""
    total = sum((volume for _, volume in days), Decimal(0))
    if len(days) != days.maxlen or not total:
        return None
    return sum((close * volume for close, volume in days), Decimal(0)) / total


class VolumeMacdCross(Block):
    """Fires on the bar the line crosses over its signal, or, `under`, under it."""

    def __init__(self, fast: int, slow: int, signal: int, under: bool = False) -> None:
        self._fast: deque[tuple[Decimal, Decimal]] = deque(maxlen=fast)
        self._slow: deque[tuple[Decimal, Decimal]] = deque(maxlen=slow)
        self._signal = _Exponential(signal)
        self._side = -1 if under else 1
        self._last: int | None = None  #: the side last strictly on, 0 never yet, None not known

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        day = (bar.close, Decimal(bar.volume))
        self._fast.append(day)
        self._slow.append(day)
        fast, slow = _weighted(self._fast), _weighted(self._slow)
        if fast is None or slow is None:
            return False
        signal = self._signal.add(fast - slow)
        if signal is None:
            return False
        gap = fast - slow - signal
        side = (gap > TIE) - (gap < -TIE)
        crossed = self._last is not None and side == self._side != self._last
        self._last = side or self._last or 0
        return crossed


VOLUME_MACD_BLOCKS = {
    name: Spot(kind, make, {"fast": DAYS_RANGE, "slow": DAYS_RANGE, "signal": DAYS_RANGE})
    for name, kind, make in (
        ("volume_macd_crosses_over_signal", Kind.ENTRY, VolumeMacdCross),
        ("volume_macd_crosses_under_signal", Kind.EXIT, partial(VolumeMacdCross, under=True)),
    )
}
