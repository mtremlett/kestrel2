"""block_own_macd_signal - the MACD line against its signal line (g289): the line is the `fast`-day
exponential average of the closes less the `slow`-day one, the signal line the `signal`-day one of
the line. Each begins as the plain mean of its first values, as many as its days, then moves two
over days plus one of the way to each new value. The buy fires on the day the gap (line less
signal) is over nothing and yesterday's was not, so never on the first gap known; the sale on any
day it is under nothing. A gap under a millionth either way is nothing."""

from __future__ import annotations

from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot

NO_GAP = Decimal("0.000001")  #: a gap smaller than this either way is nothing


class _Average:
    """The exponential average of the values shown it, none till it has seen `n` of them."""

    def __init__(self, n: int) -> None:
        self._n = n
        self._first: list[Decimal] = []  #: the values its plain mean begins from
        self._value: Decimal | None = None

    def see(self, value: Decimal) -> Decimal | None:
        """Shown the next value: the average now."""
        if self._value is not None:
            self._value += 2 * (value - self._value) / (self._n + 1)
            return self._value
        self._first.append(value)
        if len(self._first) == self._n:
            self._value = sum(self._first, Decimal(0)) / self._n
        return self._value


class MacdSignal(Block):
    """Fires on the day the line goes over its signal, or (`down`) on each day it is under it."""

    def __init__(self, fast: int, slow: int, signal: int, down: bool = False) -> None:
        self._fast, self._slow = _Average(fast), _Average(slow)
        self._signal = _Average(signal)
        self._down = down
        self._before: Decimal | None = None  #: yesterday's gap, None while not known

    def _gap(self, close: Decimal) -> Decimal | None:
        """The line less its signal at this close, None till both are known."""
        fast, slow = self._fast.see(close), self._slow.see(close)
        if fast is None or slow is None:
            return None
        signal = self._signal.see(fast - slow)
        return None if signal is None else fast - slow - signal

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether this block's signal is on it."""
        gap = self._gap(bar.close)
        before, self._before = self._before, gap
        if gap is None:
            return False
        if self._down:
            return gap < -NO_GAP
        return before is not None and gap > NO_GAP and before <= NO_GAP


_LENGTHS = {"fast": DAYS_RANGE, "slow": DAYS_RANGE, "signal": DAYS_RANGE}
MACD_SIGNAL_BLOCKS = {
    "macd_goes_over_its_signal": Spot(Kind.ENTRY, MacdSignal, _LENGTHS),
    "macd_under_its_signal": Spot(Kind.EXIT, partial(MacdSignal, down=True), _LENGTHS),
}
