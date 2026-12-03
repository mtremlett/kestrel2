"""block_trend - the spec book's trend family: blocks read off the desk's own exponential
averages (`desk.strategy`'s `_Exponential`, held to the published tables), and the family's own
table, which `lab.blocks` spreads into its one list of blocks, so a later trend block touches
only this file and its firing in `lab.fast_trend`."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from desk.store import Bar
from desk.strategy import _Exponential
from lab.block_base import Block, Kind, Param, Spot


class _Cross(Block):
    """The `n`-bar exponential average of the close against the `slow`-bar one: fires on the
    bar it crosses over the slower (`over`) or under it, having been at or under it (at or over
    it) on the bar before; not before both were seeded on that bar."""

    def __init__(self, n: int, slow: int, over: bool) -> None:
        self._fast, self._slow, self._over = _Exponential(n), _Exponential(slow), over
        self._before: Decimal | None = None

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        fast, slow = self._fast.add(bar.close), self._slow.add(bar.close)
        before = self._before
        self._before = None if fast is None or slow is None else fast - slow
        if before is None or self._before is None:
            return False
        return before <= 0 < self._before if self._over else before >= 0 > self._before


class CrossOver(_Cross):
    """Fires on the bar the `n`-bar exponential average crosses over the `slow`-bar one."""

    def __init__(self, n: int, slow: int) -> None:
        super().__init__(n, slow, over=True)


class CrossUnder(_Cross):
    """Fires on the bar the `n`-bar exponential average crosses under the `slow`-bar one."""

    def __init__(self, n: int, slow: int) -> None:
        super().__init__(n, slow, over=False)


class Stack(Block):
    """Fires while the `a`-bar exponential average is over the `b`-bar one, and that over the
    `c`-bar one, this bar's included; not before all three are seeded."""

    def __init__(self, a: int, b: int, c: int) -> None:
        self._emas = (_Exponential(a), _Exponential(b), _Exponential(c))

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        a, b, c = (ema.add(bar.close) for ema in self._emas)
        return a is not None and b is not None and c is not None and a > b > c


class CloseOffEma(Block):
    """Fires on a close more than `pct` per cent under its `n`-bar exponential average, this
    bar's included: the close's distance from its average, in per cent, past `pct` below it."""

    def __init__(self, n: int, pct: int) -> None:
        self._ema, self._pct = _Exponential(n), pct

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        ema = self._ema.add(bar.close)
        return ema is not None and 100 * (ema - bar.close) > self._pct * ema


def table(days: Param, pct: Param) -> Mapping[str, Spot]:
    """The family's blocks by name, over the registry's own ranges of days and per cent."""
    return {
        "ema_cross_over": Spot(Kind.ENTRY, CrossOver, {"n": days, "slow": days}),
        "ema_cross_under": Spot(Kind.EXIT, CrossUnder, {"n": days, "slow": days}),
        "ema_stack": Spot(Kind.FILTER, Stack, {"a": days, "b": days, "c": days}),
        "close_off_ema": Spot(Kind.ENTRY, CloseOffEma, {"n": days, "pct": pct}),
    }
