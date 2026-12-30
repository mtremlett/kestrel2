"""block_own_video_trails - the last three of his ten video strategies (TradeIQ), as their page
trend/video_trailing_lines.md works them out: AlphaTrend, the Chandelier Exit and the Optimized
Trend Tracker. Each keeps a state, up or down, unknown at the start; a buy is the day it turns from
down to up, a sale the day it turns back, and the first day it is known is no turn.

The true range of a day is its high or the close before, the higher, less its low or the close
before, the lower; the first day has none. A Wilder average begins as the plain mean of its first
values. The chandelier sale of `lab.block_own_chandelier` is another rule."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from desk.strategy import _Wilder
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot

MOMENTUM_CHANGES = 9  #: the changes the tracker's momentum is read over
SUPPORT_PACE = Decimal(2) / 3  #: of the momentum's size, how far the support moves to each close
TRACKER_STOP_WIDTH = Decimal("0.014")  #: the tracker's stops, either side of the support
TRACKER_LINE_NUDGE = Decimal("0.007")  #: its line, off the side's stop


class _Turn(Block):
    """Fires on the day the state turns up, or (`down`) turns down."""

    def __init__(self, down: bool) -> None:
        self._down = down
        self._up: bool | None = None  #: the state; none till it is first known

    def state(self, bar: Bar, was: bool | None) -> bool | None:
        """Takes in the bar: the state after it, `was` the one before."""
        raise NotImplementedError

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the state turns the way this block waits for."""
        was = self._up
        self._up = self.state(bar, was)
        return was is not None and self._up is not was and self._up is not self._down


class _Ranged(_Turn):
    """A turn that reads true ranges."""

    def __init__(self, down: bool) -> None:
        super().__init__(down)
        self._close: Decimal | None = None  #: the close before

    def spread(self, bar: Bar) -> Decimal | None:
        """The day's true range; the first day has none."""
        before, self._close = self._close, bar.close
        return None if before is None else max(bar.high, before) - min(bar.low, before)


class AlphaTrendTurn(_Ranged):
    """The line trails the low less the mean true range while the money flow index of `n` days is
    50 or more, else the high plus it; up while the line is over its value two days back."""

    def __init__(self, n: int, down: bool = False) -> None:
        super().__init__(down)
        self._ranges: deque[Decimal] = deque(maxlen=n)
        self._flows: deque[Decimal] = deque(maxlen=n)
        self._n = n
        self._mean: Decimal | None = None  #: the day before's mean of high, low and close
        self._lines: deque[Decimal] = deque(maxlen=3)

    def state(self, bar: Bar, was: bool | None) -> bool | None:
        """The line against the one two days back; a level day keeps the state."""
        spread = self.spread(bar)
        mean = (bar.high + bar.low + bar.close) / 3
        before, self._mean = self._mean, mean
        if spread is None or before is None:
            return None
        self._ranges.append(spread)
        self._flows.append(((mean > before) - (mean < before)) * mean * bar.volume)
        if len(self._ranges) < self._n:
            return None
        width = sum(self._ranges, Decimal(0)) / self._n
        both = sum(map(abs, self._flows), Decimal(0))
        rose = sum((flow for flow in self._flows if flow > 0), Decimal(0))
        last = list(self._lines)[-1:]
        if not both or 100 * rose >= 50 * both:
            self._lines.append(max([bar.low - width, *last]))
        else:
            self._lines.append(min([bar.high + width, *last]))
        if len(self._lines) < 3 or self._lines[-1] == self._lines[0]:
            return was
        return self._lines[-1] > self._lines[0]


class ChandelierTurn(_Ranged):
    """Stops `k` Wilder average true ranges inside the `n`-day highest and lowest closes, each
    held while the close stays its side; up on a close over the last short stop, down on one
    under the last long stop."""

    def __init__(self, n: int, k: int, down: bool = False) -> None:
        super().__init__(down)
        self._closes: deque[Decimal] = deque(maxlen=n)
        self._atr, self._k = _Wilder(n), k
        self._stops: tuple[Decimal, Decimal] | None = None  #: yesterday's long and short

    def state(self, bar: Bar, was: bool | None) -> bool | None:
        """The close against yesterday's stops, then today's stops."""
        before = self._close
        spread = self.spread(bar)
        self._closes.append(bar.close)
        atr = None if spread is None else self._atr.add(spread)
        if atr is None or before is None:
            return None
        long, short = max(self._closes) - self._k * atr, min(self._closes) + self._k * atr
        if self._stops is not None:
            last_long, last_short = self._stops
            was = True if bar.close > last_short else False if bar.close < last_long else was
            long = max(long, last_long) if before > last_long else long
            short = min(short, last_short) if before < last_short else short
        self._stops = long, short
        return was


class TrendTrackerTurn(_Turn):
    """A support that follows the close as fast as its momentum, stops 1.4 per cent either side,
    and a line off the side's stop; up while the support is over the line of two days back."""

    def __init__(self, down: bool = False) -> None:
        super().__init__(down)
        self._closes: deque[Decimal] = deque(maxlen=MOMENTUM_CHANGES + 1)
        self._support: Decimal | None = None
        self._stops: tuple[Decimal, Decimal] | None = None  #: yesterday's long and short
        self._side = True  #: up to begin with
        self._lines: deque[Decimal] = deque(maxlen=3)

    def state(self, bar: Bar, _was: bool | None) -> bool | None:
        """The support, its stops and side, then the support against the older line."""
        self._closes.append(bar.close)
        if len(self._closes) <= MOMENTUM_CHANGES:
            return None
        closes = list(self._closes)
        moves = [b - a for a, b in zip(closes, closes[1:], strict=False)]
        size = sum(map(abs, moves), Decimal(0))
        weight = SUPPORT_PACE * abs(sum(moves, Decimal(0))) / size if size else Decimal(0)
        support = bar.close
        if self._support is not None:
            support = self._support + weight * (bar.close - self._support)
        self._support = support
        long, short = support * (1 - TRACKER_STOP_WIDTH), support * (1 + TRACKER_STOP_WIDTH)
        if self._stops is not None:
            last_long, last_short = self._stops
            if support > last_short:
                self._side = True
            elif support < last_long:
                self._side = False
            long = max(long, last_long) if support > last_long else long
            short = min(short, last_short) if support < last_short else short
        self._stops = long, short
        stop = long if self._side else short
        self._lines.append(
            stop * (1 + TRACKER_LINE_NUDGE if support > stop else 1 - TRACKER_LINE_NUDGE)
        )
        return support > self._lines[0] if len(self._lines) == 3 else None


_CHANDELIER = {"n": DAYS_RANGE, "k": Param(int, 1, 10)}
VIDEO_TRAIL_BLOCKS = {
    "alphatrend_turns_up": Spot(Kind.ENTRY, AlphaTrendTurn, {"n": DAYS_RANGE}),
    "alphatrend_turns_down": Spot(Kind.EXIT, partial(AlphaTrendTurn, down=True), {"n": DAYS_RANGE}),
    "chandelier_turns_up": Spot(Kind.ENTRY, ChandelierTurn, _CHANDELIER),
    "chandelier_turns_down": Spot(Kind.EXIT, partial(ChandelierTurn, down=True), _CHANDELIER),
    "trend_tracker_turns_up": Spot(Kind.ENTRY, TrendTrackerTurn, {}),
    "trend_tracker_turns_down": Spot(Kind.EXIT, partial(TrendTrackerTurn, down=True), {}),
}
