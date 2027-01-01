"""block_own_video_averages - three of his ten video strategies' averages (trend/video_averages.md).
Each part keeps a state, over or not: the Zero-Lag average over the plain exponential one; the Hull
average over itself two days back; the Alligator's lips over its jaw. A buy is the day the state
turns over, a sale the day it turns back; the first day it is known is no turn, and level is not
over. Every exponential or Wilder average begins as the plain mean of its first values. It reads no
other file of parts, whose lines a frozen row's mark would leave out (`lab.card_freeze`)."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from fractions import Fraction
from functools import partial
from math import isqrt

from desk.store import Bar
from desk.strategy import _Exponential, _Wilder
from lab.block_base import DAYS_RANGE, Block, Kind, Spot

HULL_AGAINST = 2  #: the Hull average is read against itself this many days before
JAW_LATE, LIPS_LATE = 8, 3  #: the days before as which the jaw and the lips stood


def _weighted(values: deque[Fraction], last: int) -> Fraction:
    """The linearly weighted average of the `last` newest of these, the newest the heaviest."""
    newest_first = zip(range(last, 0, -1), reversed(values), strict=False)
    return sum((w * v for w, v in newest_first), Fraction(0)) * 2 / (last * (last + 1))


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
        self._n, self._root = n, isqrt(n)
        self._closes: deque[Fraction] = deque(maxlen=n)
        self._raws: deque[Fraction] = deque(maxlen=self._root)
        self._averages: deque[Fraction] = deque(maxlen=HULL_AGAINST + 1)

    def _state(self, bar: Bar) -> bool | None:
        self._closes.append(Fraction(bar.close))
        if len(self._closes) < self._n:
            return None
        half, whole = (_weighted(self._closes, last) for last in (self._n // 2, self._n))
        self._raws.append(2 * half - whole)
        if len(self._raws) < self._root:
            return None
        self._averages.append(_weighted(self._raws, self._root))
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
