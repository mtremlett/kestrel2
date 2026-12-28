"""block_own_turtle - the Turtles' second system in our daily form (Faith, The Original Turtle
Trading Rules, 2003): a buy when the high is over the highest high of the `n` days before; a sell
on a low under the lowest of the `n` days before, or on a low at or under the stop. The stop is the
beaten high, or that day's open where the open is over it, less `k` N, never moved while held. N is
the true range smoothed over `days`: the mean of the first `days`, then (days - 1) old to one new,
as it stood at the close before the breakout; the first day's range is its high less its low."""

from __future__ import annotations

from collections import deque
from decimal import Decimal

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot


class HighOverDays(Block):
    """Fires on a high over the highest of the `n` days before, today's left out."""

    def __init__(self, n: int) -> None:
        self._highs: deque[Decimal] = deque(maxlen=n)

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        fires = len(self._highs) == self._highs.maxlen and bar.high > max(self._highs)
        self._highs.append(bar.high)
        return fires


class LowUnderDays(Block):
    """Fires on a low under the lowest of the `n` days before, today's left out."""

    def __init__(self, n: int) -> None:
        self._lows: deque[Decimal] = deque(maxlen=n)

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        fires = len(self._lows) == self._lows.maxlen and bar.low < min(self._lows)
        self._lows.append(bar.low)
        return fires


class TwoNUnderBreakout(Block):
    """Held, fires on a low at or under the stop set on the breakout bar it was bought on."""

    def __init__(self, n: int, days: int, k: int) -> None:
        self._breakout = HighOverDays(n)
        self._highs: deque[Decimal] = deque(maxlen=n)
        self._days, self._k = days, k
        self._first: list[Decimal] = []  #: the ranges before N has its first mean
        self._n: Decimal | None = None  #: N as at the close before
        self._last: Decimal | None = None  #: the close before
        self._stop: Decimal | None = None

    @property
    def ready(self) -> bool:
        """A buy is made only with a stop set to guard it."""
        return self._stop is not None

    def _ranged(self, bar: Bar) -> None:
        """Take this bar into N."""
        last = bar.close if self._last is None else self._last
        high, low = (
            (bar.high, bar.low)
            if self._last is None
            else (
                max(bar.high, last),
                min(bar.low, last),
            )
        )
        self._last = bar.close
        if self._n is not None:
            self._n = ((self._days - 1) * self._n + high - low) / self._days
            return
        self._first.append(high - low)
        if len(self._first) == self._days:
            self._n = sum(self._first, Decimal(0)) / self._days

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        broke = self._breakout.see(bar, holding)
        if broke and not holding and self._n is not None:
            self._stop = max(max(self._highs), bar.open) - self._k * self._n
        self._highs.append(bar.high)
        self._ranged(bar)
        return holding and self._stop is not None and bar.low <= self._stop


TURTLE_BLOCKS = {
    "high_over_days": Spot(Kind.ENTRY, HighOverDays, {"n": DAYS_RANGE}),
    "low_under_days": Spot(Kind.EXIT, LowUnderDays, {"n": DAYS_RANGE}),
    "two_n_under_breakout": Spot(
        Kind.STOP, TwoNUnderBreakout, {"n": DAYS_RANGE, "days": DAYS_RANGE, "k": Param(int, 1, 10)}
    ),
}
