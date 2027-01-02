"""block_own_trix - TRIX against its signal, the later form Kaufman prints: the close is smoothed
three times, each by 2 over `days` plus one, each beginning as the plain mean of its first `days`
values; TRIX is the third one's change since yesterday, a per cent of yesterday's; the signal is
the plain average of the last `signal` TRIX values, today's in. A buy as TRIX crosses over the
signal, a sale as it crosses under. A gap under a billionth of a per cent is equal, equal has not
crossed, and one already over, or under, when both are first known is no crossing. The page's third
line and divisor look misprinted: ours smooths each series from the one before it and divides by
yesterday's third one."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot

TRIX_LEVEL = Decimal("0.000000001")  #: per cent: TRIX this near its signal is on it


class _Smoothing:
    """An exponential average begun as the plain mean of its first `days` values."""

    def __init__(self, days: int) -> None:
        self._days = days
        self._first: list[Decimal] = []
        self.value: Decimal | None = None  #: None till it has seen `days` values

    def see(self, value: Decimal) -> Decimal | None:
        """Shown the next value: the average now."""
        if self.value is not None:
            self.value += 2 * (value - self.value) / (self._days + 1)
        else:
            self._first.append(value)
            if len(self._first) == self._days:
                self.value = sum(self._first, Decimal(0)) / self._days
        return self.value


class TrixCross(Block):
    """Fires on the bar TRIX crosses over its signal, or, `under`, under it."""

    def __init__(self, days: int, signal: int, under: bool = False) -> None:
        self._thrice = [_Smoothing(days) for _ in range(3)]
        self._trix: deque[Decimal] = deque(maxlen=signal)
        self._side = -1 if under else 1
        self._last: int | None = None  #: the side last strictly on, 0 never yet, None not known

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        before = self._thrice[-1].value
        value: Decimal | None = bar.close
        for smoothing in self._thrice:
            value = None if value is None else smoothing.see(value)
        if value is None or before is None:
            return False
        self._trix.append(100 * (value - before) / before)
        if len(self._trix) != self._trix.maxlen:
            return False
        gap = self._trix[-1] - sum(self._trix, Decimal(0)) / len(self._trix)
        side = (gap >= TRIX_LEVEL) - (gap <= -TRIX_LEVEL)
        crossed = self._last is not None and side == self._side != self._last
        self._last = side or self._last or 0
        return crossed


TRIX_BLOCKS = {
    name: Spot(kind, make, {"days": DAYS_RANGE, "signal": DAYS_RANGE})
    for name, kind, make in (
        ("trix_crosses_over_signal", Kind.ENTRY, TrixCross),
        ("trix_crosses_under_signal", Kind.EXIT, partial(TrixCross, under=True)),
    )
}
