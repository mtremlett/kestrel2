"""block_oscillators - the spec book's blocks that read an oscillator against its levels:
Lambert's CCI and the close's z-score, each compared on whole sums, never divided, so a
value exactly on its level is not beyond it; Wilder's RSI over its level, and Chande and Kroll's
Stoch RSI; Quong and Soudack's money flow index; and the family's one table for `lab.blocks`."""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from decimal import (
    MAX_EMAX,
    MAX_PREC,
    MIN_EMIN,
    ROUND_HALF_EVEN,
    Context,
    Decimal,
    Inexact,
    Rounded,
)
from fractions import Fraction
from functools import partial

from desk.store import Bar
from desk.strategy import ZERO
from lab.block_base import Block, Kind, Param, Spot


class _Beyond(Block):
    """The last `n` values, this bar's included; `over` says which side of its level fires."""

    def __init__(self, n: int, over: bool) -> None:
        self._values: deque[Decimal] = deque(maxlen=n)
        self._over = over

    def value(self, bar: Bar) -> Decimal:
        """The number of the bar this oscillator reads."""
        raise NotImplementedError

    def beyond(self, gap: Decimal, total: Decimal) -> bool:
        """Whether `gap`, n times this bar's value less the window's sum on the side that
        fires, is beyond the level, the window's sum being `total`."""
        raise NotImplementedError

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        self._values.append(self.value(bar))
        n = len(self._values)
        if n < (self._values.maxlen or 0):
            return False
        total = sum(self._values, ZERO)
        gap = n * self._values[-1] - total
        return self.beyond(gap if self._over else -gap, total)


class Cci(_Beyond):
    """Lambert's Commodity Channel Index of the last `n` bars: the typical price (high, low and
    close over three) less its average, over 0.015 times their mean absolute deviation. Fires
    while it is over `level` (`over`) or under minus `level`; a window with no deviation has
    no CCI and does not fire."""

    def __init__(self, n: int, level: int, over: bool) -> None:
        super().__init__(n, over)
        self._level = level

    def value(self, bar: Bar) -> Decimal:
        """Three times the typical price: the sums compare the same."""
        return bar.high + bar.low + bar.close

    def beyond(self, gap: Decimal, total: Decimal) -> bool:
        """CCI beyond the level, as 200 n gap > 3 level times the sum of |n t - total|."""
        n = len(self._values)
        spread = sum((abs(n * t - total) for t in self._values), ZERO)
        return bool(spread) and 200 * n * gap > 3 * self._level * spread


class ZScore(_Beyond):
    """The close against its `n`-bar average in (population) standard deviations, this bar's
    included. Fires while it is over `z` (`over`) or under minus `z`; a flat window has no
    deviation and does not fire."""

    def __init__(self, n: int, z: Decimal, over: bool) -> None:
        super().__init__(n, over)
        self._z = z

    def value(self, bar: Bar) -> Decimal:
        """The close."""
        return bar.close

    def beyond(self, gap: Decimal, total: Decimal) -> bool:
        """The z-score beyond `z`, as gap > 0 and n gap^2 > z^2 times the squares about the sum."""
        n = len(self._values)
        squares = sum(((n * c - total) ** 2 for c in self._values), ZERO)
        return bool(squares) and gap > 0 and n * gap * gap > self._z * self._z * squares


#: Decimal arithmetic that never rounds: a sum or product it could not hold whole would raise.
_EXACT = Context(prec=MAX_PREC, Emax=MAX_EMAX, Emin=MIN_EMIN, traps=[Inexact, Rounded])
RSI_DIGITS = 50  #: Wilder's smoothing is exact while its sums fit; then held, half-even, to these
_SMOOTH = Context(prec=RSI_DIGITS, rounding=ROUND_HALF_EVEN, Emax=MAX_EMAX, Emin=MIN_EMIN)


class RsiValue:
    """An RSI held as its smoothed gain and loss on one scale, compared with a level exactly
    and never divided: (100 - pct) gain against pct loss; 100 while nothing has been lost."""

    __slots__ = ("gain", "loss")

    def __init__(self, gain: Decimal, loss: Decimal) -> None:
        self.gain, self.loss = gain, loss

    def side(self, pct: int) -> int:
        """1 if this RSI is over `pct`, 0 on it, -1 under it."""
        left, right = _EXACT.multiply(self.gain, 100 - pct), _EXACT.multiply(self.loss, pct)
        if not self.loss:
            left, right = Decimal(100), Decimal(pct)
        return (left > right) - (left < right)

    def __gt__(self, pct: int) -> bool:
        """Whether the RSI is over `pct`."""
        return self.side(pct) > 0

    def __le__(self, pct: int) -> bool:
        """Whether the RSI is at or under `pct`."""
        return self.side(pct) <= 0

    def fraction(self) -> Fraction:
        """The RSI itself, exactly."""
        if not self.loss:
            return Fraction(100)
        return 100 * Fraction(self.gain) / Fraction(_EXACT.add(self.gain, self.loss))


class _Rsi:
    """Wilder's `n`-bar RSI of the close, bar by bar: None until `n` changes have been seen.
    Each average is kept times one scale (n, times n each bar after), so a bar adds whole
    multiples, never a quotient: (n - 1) times the old plus the change times the scale; exact
    while that fits `RSI_DIGITS` digits, then held to them, so a bar's cost never grows."""

    def __init__(self, n: int) -> None:
        self._n, self._seen, self._scale = n, 0, Decimal(n)
        self._gain = self._loss = ZERO
        self._last: Decimal | None = None

    def add(self, close: Decimal) -> RsiValue | None:
        """The RSI with this close, the last one."""
        last, self._last = self._last, close
        if last is None:
            return None
        change, n, self._seen = _SMOOTH.subtract(close, last), self._n, self._seen + 1
        gain, loss = max(change, ZERO), max(-change, ZERO)
        if self._seen > n:  # each change weighted 1/n: the old (n - 1)/n
            scale, self._scale = self._scale, _SMOOTH.multiply(self._scale, n)
            self._gain = _SMOOTH.fma(self._gain, n - 1, _SMOOTH.multiply(gain, scale))
            self._loss = _SMOOTH.fma(self._loss, n - 1, _SMOOTH.multiply(loss, scale))
        else:  # the plain average of the first n, times n
            self._gain, self._loss = _SMOOTH.add(self._gain, gain), _SMOOTH.add(self._loss, loss)
        return None if self._seen < n else RsiValue(self._gain, self._loss)


class RsiOver(Block):
    """Fires while Wilder's `n`-bar RSI of the close, this bar's included, is over `pct`; with
    no loss yet it is 100, and an RSI of exactly `pct` is not over (`RsiUnder`'s mirror)."""

    def __init__(self, n: int, pct: int) -> None:
        self._rsi, self._pct = _Rsi(n), pct

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        value = self._rsi.add(bar.close)
        return value is not None and value > self._pct


class StochRsi(Block):
    """Chande and Kroll's Stoch RSI (The New Technical Trader, 1994): where the `n`-bar RSI
    stands in the range of its last `n` values, 0 at their lowest and 100 at their highest.
    Fires while it is over `pct` (`over`) or under it, compared as 100 (RSI - lowest) against
    `pct` (highest - lowest); a window whose RSIs are all equal has no Stoch RSI."""

    def __init__(self, n: int, pct: int, over: bool) -> None:
        self._rsi, self._pct, self._over = _Rsi(n), pct, over
        self._values: deque[Fraction] = deque(maxlen=n)

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        rsi = self._rsi.add(bar.close)
        if rsi is None:
            return False
        value = rsi.fraction()
        self._values.append(value)
        if len(self._values) < (self._values.maxlen or 0):
            return False
        low, spread = min(self._values), max(self._values) - min(self._values)
        gap = 100 * (value - low) - self._pct * spread
        return bool(spread) and (gap > 0 if self._over else gap < 0)


class Mfi(Block):
    """Quong and Soudack's Money Flow Index (1989) of the last `n` changes of the typical price
    (high, low and close over three): 100 times the money (typical price times volume) of the
    bars it rose on over that of the bars it rose or fell on; a bar it held on adds none. Fires
    while it is over `pct` (`over`) or under it, compared as 100 rising against `pct` moved; a
    window with no money moved has no MFI and does not fire."""

    def __init__(self, n: int, pct: int, over: bool) -> None:
        self._pct, self._over = pct, over
        self._flows: deque[Decimal] = deque(maxlen=n)  #: + rose, - fell, 0 held
        self._last: Decimal | None = None

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        typical = bar.high + bar.low + bar.close  #: three times it: the sums compare the same
        last, self._last = self._last, typical
        if last is None:
            return False
        flow = typical * bar.volume
        self._flows.append(flow if typical > last else -flow if typical < last else ZERO)
        if len(self._flows) < (self._flows.maxlen or 0):
            return False
        rose = sum((f for f in self._flows if f > 0), ZERO)
        moved = sum((abs(f) for f in self._flows), ZERO)
        gap = 100 * rose - self._pct * moved
        return bool(moved) and (gap > 0 if self._over else gap < 0)


_DAYS, _LEVEL, _Z = Param(int, 2, 400), Param(int, 0, 300), Param(Decimal, 0, 4)
_UNDER, _OVER = Param(int, 1, 50), Param(int, 50, 99)
#: The family's blocks by name, spread into `lab.blocks.BLOCKS` once.
OSCILLATOR_BLOCKS: Mapping[str, Spot] = {
    "cci_under": Spot(Kind.ENTRY, partial(Cci, over=False), {"n": _DAYS, "level": _LEVEL}),
    "cci_over": Spot(Kind.EXIT, partial(Cci, over=True), {"n": _DAYS, "level": _LEVEL}),
    "zscore_under": Spot(Kind.ENTRY, partial(ZScore, over=False), {"n": _DAYS, "z": _Z}),
    "zscore_over": Spot(Kind.EXIT, partial(ZScore, over=True), {"n": _DAYS, "z": _Z}),
    "rsi_over": Spot(Kind.EXIT, RsiOver, {"n": _DAYS, "pct": _OVER}),
    "stoch_rsi_under": Spot(Kind.ENTRY, partial(StochRsi, over=False), {"n": _DAYS, "pct": _UNDER}),
    "stoch_rsi_over": Spot(Kind.EXIT, partial(StochRsi, over=True), {"n": _DAYS, "pct": _OVER}),
    "mfi_under": Spot(Kind.ENTRY, partial(Mfi, over=False), {"n": _DAYS, "pct": _UNDER}),
    "mfi_over": Spot(Kind.EXIT, partial(Mfi, over=True), {"n": _DAYS, "pct": _OVER}),
}
