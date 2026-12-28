"""block_own_return_over_risk - our form of the old house code's return over volatility (g506),
and a trail from the signal's close. The score is the close over the close `gain` bars before, less
one, over the yearly swing: the n - 1 deviation of the last `swing` daily log returns, times the
root of a year's days. With no swing, or too few closes, there is no score: nothing is bought on
it, and the other sales still stand. Closes only, never a high inside a day."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from math import log, sqrt
from statistics import fmean, stdev

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot
from lab.block_stops import _Walked
from lab.judge_luck import DAYS_A_YEAR


class _Closes:
    """The closes a score and a plain average are read from, today's in."""

    def __init__(self, gain: int, swing: int, mean: int) -> None:
        self._gain, self._swing, self._mean = gain, swing, mean
        self._closes: deque[float] = deque(maxlen=max(gain + 1, swing + 1, mean))

    def take(self, bar: Bar) -> None:
        self._closes.append(float(bar.close))

    def score(self) -> float | None:
        """The gain over the yearly swing; None where it cannot be told."""
        closes = list(self._closes)
        if len(closes) <= max(self._gain, self._swing):
            return None
        last = closes[-self._swing - 1 :]
        swing = stdev(log(now / before) for before, now in zip(last, last[1:], strict=False))
        if swing == 0:
            return None
        return (closes[-1] / closes[-self._gain - 1] - 1) / (swing * sqrt(DAYS_A_YEAR))

    def average(self) -> float | None:
        """The plain average of the last `mean` closes; None before there are that many."""
        closes = list(self._closes)
        return fmean(closes[-self._mean :]) if len(closes) >= self._mean else None


class LargeForRisk(Block):
    """Fires from bar `start` on where the score is over `over` and the close over its average."""

    def __init__(self, start: int, gain: int, swing: int, mean: int, over: Decimal) -> None:
        self._read = _Closes(gain, swing, mean)
        self._start, self._over, self._bars = start, float(over), 0

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._read.take(bar)
        self._bars += 1
        score, average = self._read.score(), self._read.average()
        if self._bars < self._start or score is None or average is None:
            return False
        return score > self._over and float(bar.close) > average


class RiskGoneOrUnderAverage(Block):
    """Fires on a score under `under`, or a close under its average; either alone."""

    def __init__(self, gain: int, swing: int, mean: int, under: Decimal) -> None:
        self._read, self._under = _Closes(gain, swing, mean), float(under)

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._read.take(bar)
        score, average = self._read.score(), self._read.average()
        lost = score is not None and score < self._under
        return lost or (average is not None and float(bar.close) < average)


class TrailFromSignal(_Walked):
    """Fires on a close at or under `pct` per cent below the highest close since the signal's own
    bar, the last one seen out, that bar's close in."""

    def __init__(self, pct: Decimal) -> None:
        super().__init__()
        self._keep = 1 - Decimal(pct) / 100

    def start(self, bought: Bar) -> Decimal | None:
        """The level under the signal's close."""
        return bought.close * self._keep

    def walk(self, bar: Bar, level: Decimal) -> Decimal:
        """The level raised under a higher close, never lowered."""
        return max(level, bar.close * self._keep)


_SCORE_LEVEL = Param(Decimal, 0, 10)  #: a score's level: the old code's grid was 0.5, 1 and 2
_SCORE = {"gain": DAYS_RANGE, "swing": DAYS_RANGE, "mean": DAYS_RANGE}
RETURN_OVER_RISK_BLOCKS = {
    "large_for_risk": Spot(
        Kind.ENTRY, LargeForRisk, {"start": DAYS_RANGE, **_SCORE, "over": _SCORE_LEVEL}
    ),
    "risk_gone_or_under_average": Spot(
        Kind.EXIT, RiskGoneOrUnderAverage, {**_SCORE, "under": _SCORE_LEVEL}
    ),
    "trail_from_signal": Spot(
        Kind.STOP, TrailFromSignal, {"pct": Param(Decimal, Decimal("0.1"), 50)}
    ),
}
