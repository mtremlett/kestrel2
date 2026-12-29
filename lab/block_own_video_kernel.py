"""block_own_video_kernel - two of his ten video rules (RB-1164), each turning a state: the buy
fires the day it turns from under to over, the sale the day it turns back, the first day it is
known being no turn. Ultimate RSI: `d` is the `n`-close range on a day its top rose, less that on a
day its foot fell, else the close's change; `u` is 50 plus 50 times Wilder's `n`-day average of `d`
over that of its size; the state is `u` over its `n`-day exponential average. Kernel: the state is
the weighted mean of the last `n` closes over that of the day before."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from desk.strategy import _Exponential, _Wilder, _Window
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class _Turn(Block):
    """Fires on the day the state turns to over, or (`down`) to under; a subclass reads it."""

    def __init__(self, down: bool) -> None:
        self._to, self._was = not down, None  # type: tuple[bool, bool | None]

    def state(self, close: Decimal) -> bool | None:
        """Whether over after this close, None while not known."""
        raise NotImplementedError

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the state turns the way this block waits for."""
        was, self._was = self._was, self.state(bar.close)
        return was is not None and was is not self._to and self._was is self._to


class UltimateRsiTurn(_Turn):
    """The Ultimate RSI crossing its signal."""

    def __init__(self, n: int, down: bool = False) -> None:
        super().__init__(down)
        self._closes = _Window(n)
        self._edges: tuple[Decimal, Decimal] | None = None  #: yesterday's top and foot
        self._last = Decimal(0)  #: yesterday's close
        self._moved, self._size, self._signal = _Wilder(n), _Wilder(n), _Exponential(n)

    def state(self, close: Decimal) -> bool | None:
        """Whether `u` stands over its signal."""
        self._closes.add(close)
        last, self._last = self._last, close
        if not self._closes.full:
            return None
        top, foot = self._closes.high(), self._closes.low()
        before, self._edges = self._edges, (top, foot)
        if before is None:
            return None
        rose, fell = top > before[0], foot < before[1]
        d = top - foot if rose else foot - top if fell else close - last
        moved, size = self._moved.add(d), self._size.add(abs(d))
        if moved is None or size is None:
            return None
        u = 50 + 50 * moved / size if size else Decimal(50)
        signal = self._signal.add(u)
        return None if signal is None else u > signal


class KernelTurn(_Turn):
    """The Nadaraya-Watson kernel's mean turning to rise or to fall."""

    def __init__(self, n: int, down: bool = False) -> None:
        super().__init__(down)
        #: the weight of the close `i` days back; their sum is the same each day, so left out
        self._weights = [(1 + Decimal(i * i) / 1024) ** -8 for i in range(n)]
        self._closes: deque[Decimal] = deque(maxlen=n + 1)  #: newest first

    def state(self, close: Decimal) -> bool | None:
        """Whether today's mean is over yesterday's, from the closes' changes, so level is level."""
        self._closes.appendleft(close)
        if len(self._closes) <= len(self._weights):
            return None
        days = list(self._closes)
        changes = zip(self._weights, days, days[1:], strict=False)
        return sum(w * (now - was) for w, now, was in changes) > 0


_SETTING = {"n": DAYS_RANGE}  #: the one setting of each part
VIDEO_KERNEL_BLOCKS = {
    "ultimate_rsi_turns_up": Spot(Kind.ENTRY, UltimateRsiTurn, _SETTING),
    "ultimate_rsi_turns_down": Spot(Kind.EXIT, partial(UltimateRsiTurn, down=True), _SETTING),
    "kernel_turns_up": Spot(Kind.ENTRY, KernelTurn, _SETTING),
    "kernel_turns_down": Spot(Kind.EXIT, partial(KernelTurn, down=True), _SETTING),
}
