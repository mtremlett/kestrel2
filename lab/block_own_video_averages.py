"""block_own_video_averages - three of his ten video strategies' averages (trend/video_averages.md).
Each part keeps a state, over or not: the Zero-Lag average over the plain exponential one; the Hull
average over itself two days back; the Alligator's lips over its jaw. A buy is the day the state
turns over, a sale the day it turns back; the first day it is known is no turn, and level is not
over. Every exponential or Wilder average begins as the plain mean of its first values."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from fractions import Fraction
from functools import partial
from math import isqrt

from desk.store import Bar
from desk.strategy import _Exponential, _Wilder
from lab.block_base import DAYS_RANGE, Block, Kind, Spot
from lab.block_own_hull import _wma

HULL_AGAINST = 2  #: the Hull average is read against itself this many days before
JAW_LATE, LIPS_LATE = 8, 3  #: the days before as which the jaw and the lips stood


class _StateTurns(Block):
    """Fires on the day a state turns over, or (`down`) turns back."""

    def __init__(self, down: bool) -> None:
        self._down = down
        self._over: bool | None = None  #: yesterday's state, none till known

    def _state(self, bar: Bar) -> bool | None:
        """The state after this bar, none while it is not known."""
        raise NotImplementedError

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the state turns the way this block waits for."""
        was, self._over = self._over, self._state(bar)
        return was is not None and self._over is not was and self._over is not self._down


class ZeroLagTurn(_StateTurns):
    """z over e: e the `n`-day exponential average, z that of the close plus the close less e."""

    def __init__(self, n: int, down: bool = False) -> None:
        super().__init__(down)
        self._plain, self._ahead = _Exponential(n), _Exponential(n)

    def _state(self, bar: Bar) -> bool | None:
        e = self._plain.add(bar.close)
        if e is None:
            return None
        z = self._ahead.add(bar.close + bar.close - e)
        return None if z is None else z > e


class HullTwoBackTurn(_StateTurns):
    """h over h two days before: h the root-of-`n` weighted average of twice the half-`n` one
    less the `n`-day one. Exact fractions, so a level stretch is level."""

    def __init__(self, n: int, down: bool = False) -> None:
        super().__init__(down)
        self._half = n // 2
        self._closes: deque[Fraction] = deque(maxlen=n)
        self._raws: deque[Fraction] = deque(maxlen=isqrt(n))
        self._averages: deque[Fraction] = deque(maxlen=HULL_AGAINST + 1)

    def _state(self, bar: Bar) -> bool | None:
        self._closes.append(Fraction(bar.close))
        if len(self._closes) < (self._closes.maxlen or 0):
            return None
        window = list(self._closes)
        self._raws.append(2 * _wma(window[-self._half :]) - _wma(window))
        if len(self._raws) < (self._raws.maxlen or 0):
            return None
        self._averages.append(_wma(list(self._raws)))
        if len(self._averages) <= HULL_AGAINST:
            return None
        return self._averages[-1] > self._averages[0]


class AlligatorOpens(_StateTurns):
    """Lips over jaw, each Wilder's average of the middles as it stood some days before."""

    def __init__(self, jaw: int, lips: int, down: bool = False) -> None:
        super().__init__(down)
        self._jaw, self._lips = _Wilder(jaw), _Wilder(lips)
        self._jaws: deque[Decimal | None] = deque(maxlen=JAW_LATE + 1)
        self._lipses: deque[Decimal | None] = deque(maxlen=LIPS_LATE + 1)

    def _state(self, bar: Bar) -> bool | None:
        middle = (bar.high + bar.low) / 2
        self._jaws.append(self._jaw.add(middle))
        self._lipses.append(self._lips.add(middle))
        if len(self._jaws) <= JAW_LATE or len(self._lipses) <= LIPS_LATE:
            return None
        jaw, lips = self._jaws[0], self._lipses[0]
        return None if jaw is None or lips is None else lips > jaw


_VIDEO_DAYS = {"n": DAYS_RANGE}
_JAW_AND_LIPS = {"jaw": DAYS_RANGE, "lips": DAYS_RANGE}
VIDEO_AVERAGE_BLOCKS = {
    "zero_lag_turns_up": Spot(Kind.ENTRY, ZeroLagTurn, _VIDEO_DAYS),
    "zero_lag_turns_down": Spot(Kind.EXIT, partial(ZeroLagTurn, down=True), _VIDEO_DAYS),
    "hull_two_back_turns_up": Spot(Kind.ENTRY, HullTwoBackTurn, _VIDEO_DAYS),
    "hull_two_back_turns_down": Spot(Kind.EXIT, partial(HullTwoBackTurn, down=True), _VIDEO_DAYS),
    "alligator_opens_up": Spot(Kind.ENTRY, AlligatorOpens, _JAW_AND_LIPS),
    "alligator_opens_down": Spot(Kind.EXIT, partial(AlligatorOpens, down=True), _JAW_AND_LIPS),
}
