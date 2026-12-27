"""block_own_falls - a dip bought on the first day of its fall and on no later one (RB-1022): the
day a test holds, the day before it having been read and not held, from bar `wait` + 1 on. A test
with no reading (a flat window, a week with no volume yet) makes no first day of the day after it.
The three tests are the old house code's: the close under its week's VWAP, its `n`-day z-score,
and its exponential average begun on the first close shown. Each is written here, on whole sums,
as a row is frozen under the files of the parts it names alone (`lab.card_freeze`)."""

from __future__ import annotations

from collections import deque
from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from desk.strategy import ZERO
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot


class _Read:
    """A test whose answer may be no reading at all."""

    def read(self, bar: Bar) -> bool | None:
        """Shown the next bar: whether the test holds, or None where it has no reading."""
        raise NotImplementedError


class FirstDay(Block):
    """Fires on the first day `test` holds, read and not held the day before, after `wait` bars;
    the rule reads a buy only while out of the market."""

    def __init__(self, test: _Read, wait: int) -> None:
        self._test, self._wait, self._seen = test, wait, 0
        self._was: bool | None = None

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        del holding
        self._seen += 1
        was, self._was = self._was, self._test.read(bar)
        return self._seen > self._wait and was is False and self._was is True


class _WeekUnder(_Read):
    """The close under 1 - `pct` / 100 of its week's VWAP, begun again each Monday: 300 close
    times volume under (100 - pct) times the sum of (high + low + close) times volume."""

    def __init__(self, pct: Decimal) -> None:
        self._pct, self._week, self._worth, self._volume = pct, date.min, ZERO, 0

    def read(self, bar: Bar) -> bool | None:
        """Shown the next bar: whether the test holds, or None where it has no reading."""
        if (week := bar.day - timedelta(bar.day.weekday())) != self._week:
            self._week, self._worth, self._volume = week, ZERO, 0
        self._worth += (bar.high + bar.low + bar.close) * bar.volume
        self._volume += bar.volume
        if not self._volume:
            return None
        return 300 * bar.close * self._volume < (100 - self._pct) * self._worth


class _ZUnder(_Read):
    """The close over `z` population deviations under the mean of its last `n` closes, its own in:
    n (total - n close)^2 over z^2 times the sum of (n c - total)^2; none till `n`, or flat."""

    def __init__(self, n: int, z: Decimal) -> None:
        self._closes: deque[Decimal] = deque(maxlen=n)
        self._z = z

    def read(self, bar: Bar) -> bool | None:
        """Shown the next bar: whether the test holds, or None where it has no reading."""
        closes = self._closes
        closes.append(bar.close)
        n, total = len(closes), sum(closes, ZERO)
        squares = sum(((n * c - total) ** 2 for c in closes), ZERO)
        if n < (closes.maxlen or 0) or not squares:
            return None
        under = total - n * bar.close
        return under > 0 and n * under * under > self._z * self._z * squares


class _House:
    """The old code's `n`-day exponential average, begun on the first close shown."""

    def __init__(self, n: int) -> None:
        self._n, self._ema, self._begun = n, ZERO, False

    def average(self, bar: Bar) -> Decimal:
        """Takes in the bar: the average, its close in."""
        start = self._ema if self._begun else bar.close
        self._ema, self._begun = start + (bar.close - start) * 2 / (self._n + 1), True
        return self._ema


class _EmaUnder(_House, _Read):
    """The close more than `pct` per cent under its average: always read."""

    def __init__(self, n: int, pct: Decimal) -> None:
        super().__init__(n)
        self._pct = pct

    def read(self, bar: Bar) -> bool | None:
        """Shown the next bar: whether the test holds, or None where it has no reading."""
        ema = self.average(bar)
        return 100 * (ema - bar.close) > self._pct * ema


class _EmaReached(_House, Block):
    """Fires on a close at or over its `n`-day exponential average, begun on the first close."""

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        del holding
        return bar.close >= self.average(bar)


_UNDER_PCT, _DEVIATIONS = Param(Decimal, 0, 50), Param(Decimal, 0, 4)  #: how far under
_N = {"n": DAYS_RANGE}
FALL_BLOCKS = {
    "first_day_under_week_vwap": Spot(
        Kind.ENTRY,
        lambda pct, wait: FirstDay(_WeekUnder(pct), wait),
        {"pct": _UNDER_PCT, "wait": DAYS_RANGE},
    ),
    "first_day_zscore_under": Spot(
        Kind.ENTRY,
        lambda n, z, wait: FirstDay(_ZUnder(n, z), wait),
        {**_N, "z": _DEVIATIONS, "wait": DAYS_RANGE},
    ),
    "first_day_under_house_ema": Spot(
        Kind.ENTRY,
        lambda n, pct, wait: FirstDay(_EmaUnder(n, pct), wait),
        {**_N, "pct": _UNDER_PCT, "wait": DAYS_RANGE},
    ),
    "close_at_or_over_house_ema": Spot(Kind.EXIT, _EmaReached, _N),
}
