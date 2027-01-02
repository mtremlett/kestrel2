"""block_own_kestner - Lars Kestner's oscillator with its trend filter, as Kaufman prints it: the
plain average of the last `fast` closes less that of the last `slow`, today's in both. A buy as it
is over yesterday's while Wilder's trend index over `days`, the one `adx_over` reads, is under
`level`, silent till that is known; a sale as it is under yesterday's, whatever the index. An
oscillator that stands still does nothing. Whole sums are compared, never divided ones."""

from __future__ import annotations

from collections import deque
from decimal import Decimal

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot
from lab.block_trend import AdxOver


class _Oscillator:
    """The oscillator's change since yesterday, times `fast` and `slow`."""

    def __init__(self, fast: int, slow: int) -> None:
        self._fast, self._slow = fast, slow
        self._closes: deque[Decimal] = deque(maxlen=slow)
        self._before: Decimal | None = None

    def change(self, close: Decimal) -> Decimal | None:
        """Shown the next close: None till both days' oscillators are known."""
        self._closes.append(close)
        if len(self._closes) != self._slow:
            return None
        short = sum(list(self._closes)[-self._fast :], Decimal(0))
        now = short * self._slow - sum(self._closes, Decimal(0)) * self._fast
        before, self._before = self._before, now
        return None if before is None else now - before


class _TrendIndex(AdxOver):
    """`adx_over`'s own trend index, read as a figure: "under 30" leaves 30 itself out."""

    @property
    def value(self) -> Decimal | None:
        """The index now, None till it is known."""
        return self._adx.value


class KestnerRises(Block):
    """Fires while the oscillator is over yesterday's and the trend index is under `level`."""

    def __init__(self, fast: int, slow: int, days: int, level: int) -> None:
        self._oscillator = _Oscillator(fast, slow)
        self._index, self._level = _TrendIndex(days, level), level

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        change = self._oscillator.change(bar.close)
        self._index.see(bar, holding)
        index = self._index.value
        return change is not None and index is not None and change > 0 and index < self._level


class KestnerFalls(Block):
    """Fires while the oscillator is under yesterday's."""

    def __init__(self, fast: int, slow: int) -> None:
        self._oscillator = _Oscillator(fast, slow)

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        change = self._oscillator.change(bar.close)
        return change is not None and change < 0


_KESTNER_LENGTHS = {"fast": DAYS_RANGE, "slow": DAYS_RANGE}
KESTNER_BLOCKS = {
    "kestner_oscillator_rises_untrended": Spot(
        Kind.ENTRY,
        KestnerRises,
        {**_KESTNER_LENGTHS, "days": DAYS_RANGE, "level": Param(int, 1, 99)},
    ),
    "kestner_oscillator_falls": Spot(Kind.EXIT, KestnerFalls, _KESTNER_LENGTHS),
}
