"""block_trend - the spec book's trend family: blocks read off the desk's own exponential
averages (`desk.strategy`'s `_Exponential`, held to the published tables), and the family's own
table, which `lab.blocks` spreads into its one list of blocks, so a later trend block touches
only this file."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from desk.store import Bar
from desk.strategy import ZERO, _Exponential, _Supertrend, _Wilder
from lab import block_parabolic
from lab.block_bands import CloseUnderEma
from lab.block_base import Block, Kind, Param, Spot
from lab.block_oscillators import RsiReader

_MULT = Param(Decimal, 1, 6)  #: average true ranges wide: his 3, the desk 2 to 4
_LEVEL = Param(int, 1, 99)  #: an RSI level: his RSI_MOMENTUM_EMA buys on crossing 45 to 60
_OFF = Param(Decimal, 0, 50)  #: per cent off the average: his EMA_DISTANCE_REVERT 0.5 to 1.5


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
    `c`-bar one, this bar's included (`broken`: while it is not); not before all three seed."""

    def __init__(self, a: int, b: int, c: int, broken: bool = False) -> None:
        self._emas = (_Exponential(a), _Exponential(b), _Exponential(c))
        self._broken = broken

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        a, b, c = (ema.add(bar.close) for ema in self._emas)
        return a is not None and b is not None and c is not None and (a > b > c) != self._broken


class StackBroken(Stack):
    """Fires while the three averages are seeded and not stacked `a` over `b` over `c`."""

    def __init__(self, a: int, b: int, c: int) -> None:
        super().__init__(a, b, c, broken=True)


class _TrueRange:
    """Wilder's `n`-bar average of the true range: each bar's high less its low, or further
    from the close before; None until its first `n` bars are seen."""

    def __init__(self, n: int) -> None:
        self._range = _Wilder(n)
        self._last: Decimal | None = None

    def add(self, bar: Bar) -> Decimal | None:
        """Takes in the bar; the average true range, this bar's included."""
        spread = bar.high - bar.low
        if self._last is not None:
            spread = max(spread, abs(bar.high - self._last), abs(bar.low - self._last))
        self._last = bar.close
        return self._range.add(spread)


class CloseOverEma(Block):
    """Fires on a close over its `n`-bar exponential average plus `mult` of Wilder's `atr`-bar
    average true range, this bar's included, not before both are seeded: Keltner's upper band
    as it is drawn today; at `mult` 0, the average itself. A close on the band is not over."""

    def __init__(self, n: int, atr: int = 1, mult: Decimal = ZERO) -> None:
        self._ema, self._range, self._mult = _Exponential(n), _TrueRange(atr), mult

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        ema, width = self._ema.add(bar.close), self._range.add(bar)
        return ema is not None and width is not None and bar.close > ema + self._mult * width


class CloseOffEma(Block):
    """Fires on a close more than `pct` per cent under its `n`-bar exponential average, this
    bar's included: the close's distance from its average, in per cent, past `pct` below it."""

    def __init__(self, n: int, pct: Decimal) -> None:
        self._ema, self._pct = _Exponential(n), pct

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        ema = self._ema.add(bar.close)
        return ema is not None and 100 * (ema - bar.close) > self._pct * ema


class AdxOver(Block):
    """Fires while Wilder's `n`-bar average directional index (New Concepts in Technical Trading
    Systems, 1978), this bar's included, is over `pct`: the smoothed spread of the up and down
    moves over their sum, in per cent (the true range cancels from his +DI and -DI), averaged
    his way; not before its first `n` such spreads. No move either way is no direction: 0."""

    def __init__(self, n: int, pct: int) -> None:
        self._up, self._down, self._adx = _Wilder(n), _Wilder(n), _Wilder(n)
        self._before: Bar | None = None
        self._pct = pct

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        before, self._before = self._before, bar
        if before is None:
            return False
        rise, fall = bar.high - before.high, before.low - bar.low
        up = self._up.add(rise if rise > max(fall, ZERO) else ZERO)
        down = self._down.add(fall if fall > max(rise, ZERO) else ZERO)
        if up is None or down is None:
            return False
        spread = ZERO if up + down == 0 else 100 * abs(up - down) / (up + down)
        adx = self._adx.add(spread)
        return adx is not None and adx > self._pct


class SupertrendUp(Block):
    """Fires on a close over the day before's upper band of Seban's Supertrend at `n` days and
    `mult` average true ranges: the desk's own `supertrend_10_3` rule's buy, read off its bands."""

    def __init__(self, n: int, mult: Decimal) -> None:
        self._rule = _Supertrend(n, mult)

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        return self._rule.step(bar, False)


class SupertrendDown(Block):
    """Fires on a close under the day before's lower band of Seban's Supertrend at `n` days and
    `mult` average true ranges: the desk's own rule's sell; not before its first `n` bars."""

    def __init__(self, n: int, mult: Decimal) -> None:
        self._rule, self._n, self._seen = _Supertrend(n, mult), n, 0

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        banded, self._seen = self._seen >= self._n, self._seen + 1
        stays = self._rule.step(bar, banded)
        return banded and not stays


class CloseReclaimsEma(Block):
    """Fires on a close back over its `fast`-bar exponential average, at or under it on the bar
    before, while over its `n`-bar (trend) average: a pullback in an uptrend, reclaimed."""

    def __init__(self, n: int, fast: int) -> None:
        self._fast, self._trend = _Exponential(fast), CloseOverEma(n)
        self._before: bool | None = None

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        fast, trend = self._fast.add(bar.close), self._trend.see(bar, holding)
        before, self._before = self._before, None if fast is None else bar.close > fast
        return before is False and self._before is True and trend


class _RsiCross(RsiReader):
    """Fires on the bar Wilder's `n`-bar RSI of the close crosses over `pct` (`over`: over it
    on this bar, at or under it on the bar before) or back (at or under, from over); not
    before the RSI was seen on both."""

    def __init__(self, n: int, pct: int, over: bool) -> None:
        super().__init__(n)
        self._pct, self._over = pct, over
        self._before: bool | None = None

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        value = self.rsi.read(bar)
        before, self._before = self._before, None if value is None else value > self._pct
        if before is None or self._before is None:
            return False
        return before != self._over == self._before


class RsiCrossOver(_RsiCross):
    """Fires on the bar Wilder's `n`-bar RSI crosses over `pct`, from at or under it."""

    def __init__(self, n: int, pct: int) -> None:
        super().__init__(n, pct, over=True)


class RsiCrossUnder(_RsiCross):
    """Fires on the bar Wilder's `n`-bar RSI falls to or under `pct`, from over it."""

    def __init__(self, n: int, pct: int) -> None:
        super().__init__(n, pct, over=False)


class RsiAtOrUnder(RsiReader):
    """Fires while Wilder's `n`-bar RSI, this bar's included, is at or under `pct` (his
    EMA_PULLBACK_RECLAIM's RSI max); not before it is seen."""

    def __init__(self, n: int, pct: int) -> None:
        super().__init__(n)
        self._pct = pct

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        value = self.rsi.read(bar)
        return value is not None and value <= self._pct


def table(days: Param, pct: Param) -> Mapping[str, Spot]:
    """The family's blocks by name, over the registry's own ranges of days and per cent."""
    return {
        "ema_cross_over": Spot(Kind.ENTRY, CrossOver, {"n": days, "slow": days}),
        "ema_cross_under": Spot(Kind.EXIT, CrossUnder, {"n": days, "slow": days}),
        "ema_stack": Spot(Kind.FILTER, Stack, {"a": days, "b": days, "c": days}),
        "ema_stack_broken": Spot(Kind.EXIT, StackBroken, {"a": days, "b": days, "c": days}),
        "close_over_ema": Spot(Kind.FILTER, CloseOverEma, {"n": days}),
        "close_off_ema": Spot(Kind.ENTRY, CloseOffEma, {"n": days, "pct": _OFF}),
        #: his EMA_DISTANCE_REVERT's sell: the close back over the average its buy measured from
        "close_back_over_ema": Spot(Kind.EXIT, CloseOverEma, {"n": days}),
        "close_under_ema_stop": Spot(Kind.STOP, CloseUnderEma, {"n": days}),
        "close_reclaims_ema": Spot(Kind.ENTRY, CloseReclaimsEma, {"n": days, "fast": days}),
        "rsi_cross_over": Spot(Kind.ENTRY, RsiCrossOver, {"n": days, "pct": _LEVEL}),
        "rsi_cross_under": Spot(Kind.EXIT, RsiCrossUnder, {"n": days, "pct": _LEVEL}),
        "rsi_at_or_under": Spot(Kind.FILTER, RsiAtOrUnder, {"n": days, "pct": _LEVEL}),
        #: Appel's MACD line, the fast average less the slow, crosses zero as the averages cross
        "macd_over_zero": Spot(Kind.ENTRY, CrossOver, {"n": days, "slow": days}),
        "macd_under_zero": Spot(Kind.EXIT, CrossUnder, {"n": days, "slow": days}),
        "adx_over": Spot(Kind.FILTER, AdxOver, {"n": days, "pct": pct}),
        "close_over_keltner_atr": Spot(
            Kind.ENTRY, CloseOverEma, {"n": days, "atr": days, "mult": _MULT}
        ),
        "supertrend_up": Spot(Kind.ENTRY, SupertrendUp, {"n": days, "mult": _MULT}),
        "supertrend_down": Spot(Kind.EXIT, SupertrendDown, {"n": days, "mult": _MULT}),
        **block_parabolic.PARABOLIC_BLOCKS,  #: its own file, so a row naming it is not frozen here
    }
