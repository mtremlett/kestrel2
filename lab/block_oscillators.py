"""block_oscillators - the spec book's blocks that read an oscillator against its levels:
Lambert's CCI and the close's z-score, each compared on whole sums, never divided, so a
value exactly on its level is not beyond it; and the family's one table for `lab.blocks`."""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from decimal import Decimal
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


_DAYS, _LEVEL, _Z = Param(int, 2, 400), Param(int, 0, 300), Param(Decimal, 0, 4)
#: The family's blocks by name, spread into `lab.blocks.BLOCKS` once.
OSCILLATOR_BLOCKS: Mapping[str, Spot] = {
    "cci_under": Spot(Kind.ENTRY, partial(Cci, over=False), {"n": _DAYS, "level": _LEVEL}),
    "cci_over": Spot(Kind.EXIT, partial(Cci, over=True), {"n": _DAYS, "level": _LEVEL}),
    "zscore_under": Spot(Kind.ENTRY, partial(ZScore, over=False), {"n": _DAYS, "z": _Z}),
    "zscore_over": Spot(Kind.EXIT, partial(ZScore, over=True), {"n": _DAYS, "z": _Z}),
}
