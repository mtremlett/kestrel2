"""block_own_turtle_one - the Turtles' first system in our daily form (Faith, The Original Turtle
Trading Rules, 2003): a buy when the high is over the highest of the 20 days before, passed over
when the last breakout ended a winner, and then only over the highest of the 55 days before. The
stop is two N under the level beaten, or under the open where the open is over it. How a breakout
ended is kept by a trade on paper alone, one at a time, up or down: opened at the 20 days' edge or
the open beyond it, ended from the next day on at two N against it or past the ten days' far edge,
whichever is met first. On the day one ends, only the other side's breakout comes after it for
sure: it is opened, and one up is judged by how that trade ended; one up after an upward trade is
left to the days after. N is the second system's. Ours: two edges as near the open count as up."""

from __future__ import annotations

from collections import deque
from decimal import Decimal

from desk.store import Bar
from lab.block_base import Kind, Spot
from lab.block_own_turtle import TwoNUnderBreakout

_SHORT, _LONG, _OUT, _DAYS, _K = 20, 55, 10, 20, 2  #: the author's five numbers, no setting
_UP, _DOWN = 1, -1  #: which way the trade on paper went


class Breakouts(TwoNUnderBreakout):
    """The one follower of breakouts that the buy and the stop both read."""

    def __init__(self) -> None:
        super().__init__(_LONG, _DAYS, _K)
        self._lows: deque[Decimal] = deque(maxlen=_SHORT)
        #: the trade on paper: its way, where it opened and N then
        self._paper: tuple[int, Decimal, Decimal] | None = None
        self._won = False  #: whether the last one to end was a winner

    def _follow(self, bar: Bar) -> Decimal | None:
        """Take the next bar in: the level it beat, where that breakout is one to buy."""
        before = self._won
        ended = self._end(bar)
        won = before if ended == _UP else self._won  # an up trade ends after any high of its day
        level = None
        if len(self._highs) == _LONG:
            edge = max(self._highs) if won else max(list(self._highs)[-_SHORT:])
            level = edge if bar.high > edge else None
        if self._paper is None:
            self._open(bar, ended)
        self._highs.append(bar.high)
        self._lows.append(bar.low)
        self._ranged(bar)
        return level

    def _open(self, bar: Bar, ended: int) -> None:
        """Open on paper on a break of an edge of the 20 days, the one nearer the open, but never
        the way of a trade that ended on this bar."""
        if len(self._lows) < _SHORT or self._n is None:
            return
        high, low = max(list(self._highs)[-_SHORT:]), min(self._lows)
        broke = []
        if ended != _UP and bar.high > high:
            broke.append((_UP, max(high, bar.open)))
        if ended != _DOWN and bar.low < low:
            broke.append((_DOWN, min(low, bar.open)))
        if broke:
            way, at = min(broke, key=lambda side: abs(side[1] - bar.open))
            self._paper = (way, at, self._n)

    def _end(self, bar: Bar) -> int:
        """End the trade on paper if this bar meets its stop or passes the ten days' far edge: the
        way of the one ended, or 0 where none did."""
        if self._paper is None:
            return 0
        way, opened, n = self._paper
        stop = opened - way * _K * n
        if way == _UP:
            edge = min(list(self._lows)[-_OUT:])
            met, level = bar.low <= stop or bar.low < edge, max(stop, edge)
            price = min(level, bar.open)
        else:
            edge = max(list(self._highs)[-_OUT:])
            met, level = bar.high >= stop or bar.high > edge, min(stop, edge)
            price = max(level, bar.open)
        if not met:
            return 0
        self._won, self._paper = way * (price - opened) > 0, None
        return way


class TurtleOneBreakout(Breakouts):
    """Fires on a breakout of the first system that is not passed over."""

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        return self._follow(bar) is not None


class TwoNUnderTurtleOne(Breakouts):
    """Held, fires on a low at or under the stop set on the breakout bar it was bought on."""

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        n = self._n
        level = self._follow(bar)
        if level is not None and not holding and n is not None:
            self._stop = max(level, bar.open) - _K * n
        return holding and self._stop is not None and bar.low <= self._stop


TURTLE_ONE_BLOCKS = {
    "turtle_one_breakout": Spot(Kind.ENTRY, TurtleOneBreakout, {}),
    "two_n_under_turtle_one": Spot(Kind.STOP, TwoNUnderTurtleOne, {}),
}
