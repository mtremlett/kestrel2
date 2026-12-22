"""block_cards - the spec book's parts that the faithful one-fund cards need. A pattern is read from
the last few bars alone, this one's included, and is silent until it has seen them all; a close "at
an n-day low" is the lowest of `n` closes, its own the last."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Mapping
from functools import partial
from itertools import pairwise

from desk.store import Bar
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


class BarOrLater(Block):
    """Allows from the `n`-th bar shown on, the first being bar 1."""

    def __init__(self, n: int) -> None:
        self._to_go = n

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        del bar, holding
        self._to_go -= 1
        return self._to_go <= 0


_ANY = Param(int, 1, 400)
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
}
