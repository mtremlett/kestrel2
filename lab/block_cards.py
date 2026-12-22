"""block_cards - the spec book's pattern parts that the faithful one-fund cards need, each an entry
read from the last few bars alone, this one's included, and silent until it has seen them all.
A close "at an n-day low" is the lowest of `n` closes, its own the last."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Mapping
from functools import partial
from itertools import pairwise

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot

Bars = tuple[Bar, ...]  #: the last few bars, oldest first


class Pattern(Block):
    """Fires when the last `bars` bars, this one the last, have the shape `test` looks for."""

    def __init__(self, bars: int, test: Callable[[Bars], bool]) -> None:
        self._seen: deque[Bar] = deque(maxlen=bars)
        self._test = test

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires, never while a trade is open."""
        self._seen.append(bar)
        full = len(self._seen) == self._seen.maxlen
        return full and not holding and self._test(tuple(self._seen))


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


#: the parts by name, to be spread into `lab.blocks.BLOCKS` as each family's table is
CARD_BLOCKS: Mapping[str, Spot] = {
    #: `n` outside days in a row (g2148: two)
    "outside_run": Spot(Kind.ENTRY, lambda n: Pattern(n + 1, _outside), {"n": DAYS_RANGE}),
    #: a close at an `n`-day low when none of the `quiet` days before was at one (g2151, g2152)
    "fresh_low": Spot(
        Kind.ENTRY,
        lambda n, quiet: Pattern(n + quiet, partial(_fresh_low, n)),
        {"n": DAYS_RANGE, "quiet": Param(int, 1, 400)},
    ),
    #: a close at an `n`-day low, then a day that trades at a new one and closes up (g2156)
    "low_turns_up": Spot(Kind.ENTRY, lambda n: Pattern(n + 1, _low_turns_up), {"n": DAYS_RANGE}),
    #: an `n`-day low and an `n`-day highest close on one day (g2067)
    "low_then_high": Spot(Kind.ENTRY, lambda n: Pattern(n, _low_then_high), {"n": DAYS_RANGE}),
    #: a down day after `run` or more higher closes to an `n`-day highest close (g2147)
    "down_after_rise": Spot(
        Kind.ENTRY,
        lambda n, run: Pattern(max(n, run + 1) + 1, partial(_down_after_rise, n, run)),
        {"n": DAYS_RANGE, "run": Param(int, 1, 400)},
    ),
}
