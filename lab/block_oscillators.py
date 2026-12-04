"""block_oscillators - the spec book's blocks that read an oscillator against its levels:
Lambert's CCI and the close's z-score, each compared on whole sums, never divided, so a
value exactly on its level is not beyond it; Wilder's RSI over its level, and Chande and Kroll's
Stoch RSI; Quong and Soudack's money flow index; and the family's one table for `lab.blocks`."""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from decimal import Decimal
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


class _Rsi:
    """Wilder's `n`-bar RSI of the close, bar by bar, in exact fractions: None until `n` changes
    have been seen. Never rounded, so equal RSIs are equal and one on its level is on it."""

    def __init__(self, n: int) -> None:
        self._n, self._seen = n, 0
        self._gain = self._loss = Fraction(0)
        self._last: Decimal | None = None

    def add(self, close: Decimal) -> Fraction | None:
        """The RSI with this close, the last one; 100 while nothing has been lost."""
        last, self._last = self._last, close
        if last is None:
            return None
        change, n, self._seen = Fraction(close - last), self._n, self._seen + 1
        gain, loss = max(change, Fraction(0)), max(-change, Fraction(0))
        if self._seen > n:  # each change weighted 1/n
            self._gain, self._loss = (
                (self._gain * (n - 1) + gain) / n,
                (self._loss * (n - 1) + loss) / n,
            )
        else:  # the plain average of the first n
            self._gain, self._loss = self._gain + gain / n, self._loss + loss / n
        if self._seen < n:
            return None
        return Fraction(100) if not self._loss else 100 * self._gain / (self._gain + self._loss)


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
        value = self._rsi.add(bar.close)
        if value is None:
            return False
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
