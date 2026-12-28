"""block_own_falls - the old house code's dips bought on the first day of a fall alone (g735, g616,
g622, and the two indices of `lab.block_own_indices`): a day a reading is under its buy level and
the day before it was known and was not. Each sells on any day the reading is over its sell level,
or at it given `at`. A reading not known is no fall and no rise, and the day after it no first
day; one known again after a weekend carries its run on."""

from __future__ import annotations

from collections import deque
from datetime import date
from decimal import Decimal

from desk.store import Bar
from desk.strategy import ZERO
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot
from lab.block_vwap import monday, weight

_ONE = Decimal(1)


class Fall(Block):
    """Fires on the first day its reading falls under `low` or, `low` being None, on a day it
    stands over `high` (or at it, given `at`); alike in the market and out of it."""

    def __init__(self, low: Decimal | None, high: Decimal, at: bool = False) -> None:
        self._low, self._high, self._at = low, high, at
        self._was: bool | None = None  #: whether the day before was under `low`, if known

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        del holding
        got = self._read(bar)
        if self._low is None:
            return got is not None and (got > self._high or self._at and got == self._high)
        was, self._was = self._was, None if got is None else got < self._low
        return bool(self._was) and was is False

    def _read(self, bar: Bar) -> Decimal | None:
        """The reading with this bar in; None while it is not known."""
        raise NotImplementedError


class WeekPrice(Fall):
    """The close over its week's average price so far, (high + low + close) / 3 by volume, begun
    again each Monday; not known with no volume in the week."""

    def __init__(self, permille: int) -> None:
        super().__init__(1 - Decimal(permille) / 1000, _ONE)
        self._week: date | None = None
        self._worth, self._volume = ZERO, 0

    def _read(self, bar: Bar) -> Decimal | None:
        """The close over the week's average with this bar in."""
        if monday(bar.day) != self._week:
            self._week, self._worth, self._volume = monday(bar.day), ZERO, 0
        self._worth, self._volume = self._worth + weight(bar), self._volume + bar.volume
        return 3 * bar.close * self._volume / self._worth if self._worth else None


class AgainstEma(Fall):
    """The close over its `n`-day exponential average, begun on the first close shown."""

    def __init__(self, n: int, permille: int | None = None) -> None:
        super().__init__(None if permille is None else 1 - Decimal(permille) / 1000, _ONE, True)
        self._ema: Decimal | None = None
        self._n = n

    def _read(self, bar: Bar) -> Decimal:
        """The close over the average with this close in."""
        ema = bar.close if self._ema is None else self._ema
        self._ema = ema + (bar.close - ema) * 2 / (self._n + 1)
        return bar.close / self._ema


class Score(Fall):
    """How many deviations the close stands from the mean of its last `n` closes, today in, all
    over `n`, as the deviations times their size; not known before `n` closes, nor on no movement."""

    def __init__(self, n: int, tenths: int, over: bool = False) -> None:
        level = (Decimal(tenths) / 10) ** 2
        super().__init__(None if over else -level, level)
        self._closes: deque[Decimal] = deque(maxlen=n)

    def _read(self, bar: Bar) -> Decimal | None:
        """The close's score with this close in."""
        self._closes.append(bar.close)
        n = len(self._closes)
        if n < (self._closes.maxlen or 0):
            return None
        mean = sum(self._closes, ZERO) / n
        spread, off = sum(((c - mean) ** 2 for c in self._closes), ZERO) / n, bar.close - mean
        return off * abs(off) / spread if spread else None


_PERMILLE, _TENTHS = Param(int, 1, 500), Param(int, 1, 50)  #: thousandths under; deviations
FALL_BLOCKS = {
    "week_price_falls_under": Spot(Kind.ENTRY, WeekPrice, {"permille": _PERMILLE}),
    "ema_falls_under": Spot(Kind.ENTRY, AgainstEma, {"n": DAYS_RANGE, "permille": _PERMILLE}),
    "close_at_or_over_house_ema": Spot(Kind.EXIT, AgainstEma, {"n": DAYS_RANGE}),
    "score_falls_under": Spot(Kind.ENTRY, Score, {"n": DAYS_RANGE, "tenths": _TENTHS}),
    "score_over": Spot(
        Kind.EXIT, lambda n, tenths: Score(n, tenths, True), {"n": DAYS_RANGE, "tenths": _TENTHS}
    ),
}
