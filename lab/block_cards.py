"""block_cards - the spec book's parts that the faithful one-fund cards need. A pattern is read from
the last few bars alone, this one's included, and is silent until it has seen them all; a close "at
an n-day low" is the lowest of `n` closes, its own the last. The house parts (the old code's CCI,
Supertrend and exponential average) run from the first bar shown, each as its own card writes it."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Mapping
from decimal import Decimal
from functools import partial
from itertools import pairwise

from desk.store import Bar
from desk.strategy import ZERO, _Window, lower_band
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot

Bars = tuple[Bar, ...]  #: the last few bars, oldest first


class Pattern(Block):
    """Fires when the last `bars` bars, this one the last, have the shape `test` looks for; an
    entry's only while out of the market, an exit's (`leaves`) only while in it."""

    def __init__(self, bars: int, test: Callable[[Bars], bool], leaves: bool = False) -> None:
        self._seen: deque[Bar] = deque(maxlen=bars)
        self._test, self._leaves = test, leaves

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._seen.append(bar)
        full = len(self._seen) == self._seen.maxlen
        return full and bool(holding) == self._leaves and self._test(tuple(self._seen))


def _outside(bars: Bars) -> bool:
    """Every bar has a higher high and a lower low than the bar before it."""
    return all(now.high > was.high and now.low < was.low for was, now in pairwise(bars))


def _fresh_low(n: int, bars: Bars) -> bool:
    """The last close is under the `n` - 1 before it, and no earlier one here was under its own."""
    closes = [bar.close for bar in bars]
    lows = [closes[at] < min(closes[at + 1 - n : at]) for at in range(n - 1, len(closes))]
    return lows[-1] and not any(lows[:-1])


def _low_turns_up(bars: Bars) -> bool:
    """The bar before closed lowest of all before it; this one goes lower still and closes up."""
    *before, was, now = bars
    lowest = was.close <= min(bar.close for bar in before)
    return lowest and now.low < min(bar.low for bar in (*before[1:], was)) and now.close > was.close


def _low_then_high(bars: Bars) -> bool:
    """This bar's low is under every low before it, and its close over every close."""
    *before, now = bars
    return now.low < min(b.low for b in before) and now.close > max(b.close for b in before)


def _down_after_rise(n: int, run: int, bars: Bars) -> bool:
    """A close under the one before, which was the highest of `n` and ended `run` higher closes."""
    *closes, was, now = (bar.close for bar in bars)
    rose = all(low < high for low, high in pairwise((*closes, was)[-run - 1 :]))
    return now < was and rose and was >= max(closes[1 - n :])


def _at_channel(top: bool, bars: Bars) -> bool:
    """The last close is at or beyond an end of the closes before it. Where those are all equal
    there is no channel and nothing is done, however far the last one lies. So g74's card, U and D
    being the highest and lowest of the days before: its step 2, "If U = D: do nothing today", and
    its point 9, "Band of no width (the T earlier closes all equal) ... OURS: no trade"."""
    *before, now = (bar.close for bar in bars)
    low, high = min(before), max(before)
    return low < high and (now >= high if top else now <= low)


def _over(short: int, long: int, bars: Bars) -> bool:
    """The mean of the last `short` closes is over that of the last `long`; compared on sums, never
    divided, so that two equal means are equal."""
    closes = [bar.close for bar in bars]
    return sum(closes[-short:]) * long > sum(closes[-long:]) * short


def _stacked(n: int, middle: int, slow: int, bars: Bars) -> bool:
    """The three plain averages stand shortest over middle over longest."""
    return _over(n, middle, bars) and _over(middle, slow, bars)


def _averages(leaves: bool, test: Callable[..., bool], *days: int) -> Pattern:
    """A pattern on plain averages of so many days, each longer than the one before or refused."""
    if list(days) != sorted(set(days)):
        raise ValueError(f"averages of {days} days: not each longer than the one before")
    return Pattern(days[-1], partial(test, *days), leaves)


def _not_over(n: int, slow: int, bars: Bars) -> bool:
    """The shorter plain average is at or under the longer."""
    return not _over(n, slow, bars)


class _Alike(Block):
    """A part that answers alike in the market and out of it."""

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        del holding
        return self.fires(bar)

    def fires(self, bar: Bar) -> bool:
        """Whether the block fires on this bar, taken in."""
        raise NotImplementedError


class BarOrLater(Block):
    """Allows from the `n`-th bar shown on, the first being bar 1."""

    def __init__(self, n: int) -> None:
        self._to_go = n

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        del bar, holding
        self._to_go -= 1
        return self._to_go <= 0


class HouseEma(_Alike):
    """Allows a close over its `n`-bar exponential average, started on the first close shown."""

    def __init__(self, n: int) -> None:
        self._ema: Decimal | None = None
        self._n = n

    def fires(self, bar: Bar) -> bool:
        """Whether the block fires on this bar, taken in."""
        before = bar.close if self._ema is None else self._ema
        self._ema = before + (bar.close - before) * 2 / (self._n + 1)
        return bar.close > self._ema


class HouseCci(_Alike):
    """Fires when the old code's CCI crosses `level`: over it, or `under` it. Each day's distance is
    from that day's own `n`-bar mean of the typical price, and `n` such distances are averaged; it
    is 0 until they are known, and on a flat window."""

    def __init__(self, n: int, level: int = 0, under: bool = False) -> None:
        self._typical: deque[Decimal] = deque(maxlen=n)
        self._apart: deque[Decimal] = deque(maxlen=n)
        self._n, self._level, self._under, self._was = n, level, under, ZERO

    def _cci(self, bar: Bar) -> Decimal:
        """The figure with this bar in; the typical price is left times three, which cancels."""
        self._typical.append(bar.high + bar.low + bar.close)
        if len(self._typical) < self._n:
            return ZERO
        gap = self._typical[-1] - sum(self._typical, ZERO) / self._n
        self._apart.append(abs(gap))
        spread = sum(self._apart, ZERO) * 15 / 1000 / self._n
        return gap / spread if len(self._apart) == self._n and spread else ZERO

    def fires(self, bar: Bar) -> bool:
        """Whether the block fires on this bar, taken in."""
        was, self._was = self._was, self._cci(bar)
        if self._under:
            return self._was < self._level <= was
        return was <= self._level < self._was


class HouseTurn(_Alike):
    """Fires when the close crosses the old code's Supertrend line: over it, or `under` it. The line
    starts on the second bar, in state up; its range is Wilder's, started on the first bar's own;
    a close is asked against the line that already holds this bar's."""

    def __init__(self, n: int, mult: Decimal, under: bool = False) -> None:
        self._n, self._mult, self._under, self._up = n, mult, under, True
        self._atr = self._last = ZERO
        self._line: Decimal | None = None
        self._first = True

    def _move(self, bar: Bar) -> Decimal:
        """The line after this bar, its state turned where the close is past it."""
        self._atr += (max(bar.high, self._last) - min(bar.low, self._last) - self._atr) / self._n
        mid, wide = (bar.high + bar.low) / 2, self._mult * self._atr
        under, over = mid - wide, mid + wide
        if self._up:
            line = under if self._line is None else max(under, self._line)
        else:
            line = over if self._line is None else min(over, self._line)
        if bar.close < line if self._up else bar.close > line:
            self._up = not self._up
            return under if self._up else over
        return line

    def fires(self, bar: Bar) -> bool:
        """Whether the block fires on this bar, taken in."""
        was, last = self._line, self._last
        if self._first:
            self._first, self._atr = False, bar.high - bar.low
        else:
            self._line = self._move(bar)
        self._last = bar.close
        if was is None or self._line is None:
            return False
        if self._under:
            return bar.close < self._line and last >= was
        return bar.close > self._line and last <= was


class SqueezeBreakout(_Alike):
    """Fires on a close over its upper band, 2 deviations over the `n`-bar average, when one of the
    last `ago` bars, this one's included, was a Squeeze day: its band width in the lowest `pct` per
    cent of the range the widths made over the `look` bars that end with it."""

    def __init__(self, n: int, look: int, pct: int, ago: int) -> None:
        self._closes, self._widths = _Window(n), _Window(look)
        self._squeezed: deque[bool] = deque(maxlen=ago)
        self._pct = pct

    def fires(self, bar: Bar) -> bool:
        """Whether the block fires on this bar, taken in."""
        self._closes.add(bar.close)
        if not self._closes.full:
            return False
        mean, dev = self._closes.mean(), self._closes.deviation()
        width = 4 * dev / mean
        self._widths.add(width)
        if not self._widths.full:
            return False
        low, high = self._widths.low(), self._widths.high()
        self._squeezed.append(100 * (width - low) <= self._pct * (high - low))
        return any(self._squeezed) and bar.close > mean + 2 * dev


class LowTouchesBand(_Alike):
    """Fires on a low at or under the same bar's lower band, 2 deviations under the `n`-bar
    average of the close, wherever the bar closes."""

    def __init__(self, n: int) -> None:
        self._closes = _Window(n)

    def fires(self, bar: Bar) -> bool:
        """Whether the block fires on this bar, taken in."""
        self._closes.add(bar.close)
        if not self._closes.full:
            return False
        return bar.low <= lower_band(self._closes.mean(), self._closes.deviation())


_ANY, _TIMES = Param(int, 1, 400), Param(Decimal, Decimal("0.1"), 10)
#: the parts by name, to be spread into `lab.blocks.BLOCKS` as each family's table is
CARD_BLOCKS: Mapping[str, Spot] = {
    #: `n` outside days in a row (g2148: two)
    "outside_run": Spot(Kind.ENTRY, lambda n: Pattern(n + 1, _outside), {"n": DAYS_RANGE}),
    #: a close at an `n`-day low when none of the `quiet` days before was at one (g2151, g2152)
    "fresh_low": Spot(
        Kind.ENTRY,
        lambda n, quiet: Pattern(n + quiet, partial(_fresh_low, n)),
        {"n": DAYS_RANGE, "quiet": _ANY},
    ),
    #: a close at an `n`-day low, then a day that trades at a new one and closes up (g2156)
    "low_turns_up": Spot(Kind.ENTRY, lambda n: Pattern(n + 1, _low_turns_up), {"n": DAYS_RANGE}),
    #: an `n`-day low and an `n`-day highest close on one day (g2067)
    "low_then_high": Spot(Kind.ENTRY, lambda n: Pattern(n, _low_then_high), {"n": DAYS_RANGE}),
    #: a down day after `run` or more higher closes to an `n`-day highest close (g2147)
    "down_after_rise": Spot(
        Kind.ENTRY,
        lambda n, run: Pattern(max(n, run + 1) + 1, partial(_down_after_rise, n, run)),
        {"n": DAYS_RANGE, "run": _ANY},
    ),
    #: a close at or beyond the lowest, or the highest, of the `n` closes before it, unless those
    #: are all equal (g74, its step 2)
    "close_at_channel_low": Spot(
        Kind.ENTRY, lambda n: Pattern(n + 1, partial(_at_channel, False)), {"n": DAYS_RANGE}
    ),
    "close_at_channel_high": Spot(
        Kind.EXIT, lambda n: Pattern(n + 1, partial(_at_channel, True), True), {"n": DAYS_RANGE}
    ),
    #: three plain averages stacked, and the first no longer over the second (g72)
    "averages_stacked": Spot(
        Kind.ENTRY,
        lambda n, middle, slow: _averages(False, _stacked, n, middle, slow),
        {"n": _ANY, "middle": DAYS_RANGE, "slow": Param(int, 3, 400)},  #: each longer: 1, 2, 3
    ),
    "average_not_over": Spot(
        Kind.EXIT,
        lambda n, slow: _averages(True, _not_over, n, slow),
        {"n": _ANY, "slow": DAYS_RANGE},
    ),
    #: a close under its `n`-bar plain average, as a filter (T5-5b)
    "close_under_average": Spot(
        Kind.FILTER, lambda n: Pattern(n, partial(_over, n, 1)), {"n": DAYS_RANGE}
    ),
    "bar_or_later": Spot(Kind.FILTER, BarOrLater, {"n": _ANY}),
    #: the old code's CCI over its exponential average (g411)
    "house_cci_over": Spot(Kind.ENTRY, HouseCci, {"n": DAYS_RANGE, "level": _ANY}),
    "house_cci_under_zero": Spot(Kind.EXIT, partial(HouseCci, under=True), {"n": DAYS_RANGE}),
    "close_over_house_ema": Spot(Kind.FILTER, HouseEma, {"n": DAYS_RANGE}),
    #: the old code's Supertrend (g368)
    "house_supertrend_up": Spot(Kind.ENTRY, HouseTurn, {"n": DAYS_RANGE, "mult": _TIMES}),
    "house_supertrend_down": Spot(
        Kind.EXIT, partial(HouseTurn, under=True), {"n": DAYS_RANGE, "mult": _TIMES}
    ),
    #: our squeeze breakout and its own exit (T5-7)
    "squeeze_breakout": Spot(
        Kind.ENTRY, SqueezeBreakout, {"n": DAYS_RANGE, "look": DAYS_RANGE, "pct": _ANY, "ago": _ANY}
    ),
    "low_touches_band": Spot(Kind.EXIT, LowTouchesBand, {"n": DAYS_RANGE}),
}
