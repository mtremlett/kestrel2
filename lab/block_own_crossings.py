"""block_own_crossings - Kaufman's crossings, one rule for all: a buy as a line crosses over
another, a sale as it crosses under. Equal has not crossed, and one already over, or under, when
first known is no crossing. Each measure below says how far its line is over the other today, or
None where that is not known, and then the last side is kept. Exact, never rounded, but for TRIX
and the volume-weighted MACD, where a gap under a billionth is equal."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterable
from decimal import Decimal
from fractions import Fraction
from functools import partial

from desk.store import Bar
from desk.strategy_parts import _Exponential
from lab.block_base import DAYS_RANGE, Block, Kind, Spot

Gap = Decimal | Fraction | None
TIE = Decimal("0.000000001")  #: TRIX (per cent) or the volume line this near its signal is on it
WEIGHTS = (1, 2, 2, 1)  #: the vigor index's four days, the same read from either end


class Crossing(Block):
    """Fires on the bar the measure's line crosses over the other, or, `under`, under it."""

    def __init__(
        self,
        measure: Callable[..., Callable[[Bar], Gap]],
        tie: Decimal = Decimal(0),
        under: bool = False,
        **numbers: int,
    ) -> None:
        self._gap, self._tie, self._side = measure(**numbers), tie, -1 if under else 1
        self._last: int | None = None  #: the side last strictly on, 0 never yet, None not known

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        gap = self._gap(bar)
        if gap is None:
            return False
        side = (gap >= self._tie) - (gap <= -self._tie)
        crossed = self._last is not None and side == self._side != self._last
        self._last = side or self._last or 0
        return crossed


def _averages(short: int, long: int) -> Callable[[Bar], Gap]:
    """Two plain averages of closes: the Golden Cross, and his two-average rule."""
    closes: deque[Decimal] = deque(maxlen=long)

    def gap(bar: Bar) -> Gap:
        closes.append(bar.close)
        if len(closes) < long:
            return None
        #: the two means cross-multiplied, so that nothing is divided
        return sum(list(closes)[-short:], Decimal(0)) * long - sum(closes, Decimal(0)) * short

    return gap


def _qstick(days: int, signal: int) -> Callable[[Bar], Gap]:
    """Chande's Qstick, the average body (close less open), against its own average."""
    bodies: deque[Decimal] = deque(maxlen=days)
    sums: deque[Decimal] = deque(maxlen=signal)  #: Qstick times its days, each day

    def gap(bar: Bar) -> Gap:
        bodies.append(bar.close - bar.open)
        if len(bodies) != days:
            return None
        sums.append(sum(bodies, Decimal(0)))
        #: today's sum times the count of sums against their total, so that nothing is divided
        return sums[-1] * signal - sum(sums) if len(sums) == signal else None

    return gap


def _trix(days: int, signal: int) -> Callable[[Bar], Gap]:
    """TRIX, the later form: the close smoothed three times, each from the one before; TRIX is the
    third's change since yesterday, a per cent of yesterday's (the page's third line and divisor
    look misprinted). The signal is its plain average, today's in."""
    thrice = [_Exponential(days) for _ in range(3)]
    changes: deque[Decimal] = deque(maxlen=signal)

    def gap(bar: Bar) -> Gap:
        before = thrice[-1].value
        value: Decimal | None = bar.close
        for smoothing in thrice:
            value = None if value is None else smoothing.add(value)
        if value is None or before is None:
            return None
        changes.append(100 * (value - before) / before)
        return changes[-1] - sum(changes, Decimal(0)) / signal if len(changes) == signal else None

    return gap


def _weighted(values: Iterable[Fraction]) -> Fraction:
    return sum((w * v for w, v in zip(WEIGHTS, values, strict=True)), Fraction(0)) / sum(WEIGHTS)


def _vigor(days: int) -> Callable[[Bar], Gap]:
    """Ehlers' Relative Vigor Index: close less open, and high less low, weighted over four days;
    the sum of the first over `days` days over that of the second, against itself weighted."""
    four: deque[tuple[Fraction, Fraction]] = deque(maxlen=len(WEIGHTS))
    bodies: deque[Fraction] = deque(maxlen=days)
    ranges: deque[Fraction] = deque(maxlen=days)
    indexes: deque[Fraction] = deque(maxlen=len(WEIGHTS))

    def gap(bar: Bar) -> Gap:
        body = Fraction(bar.close) - Fraction(bar.open)
        four.append((body, Fraction(bar.high) - Fraction(bar.low)))
        if len(four) != len(WEIGHTS):
            return None
        body_four, range_four = zip(*four, strict=True)
        bodies.append(_weighted(body_four))
        ranges.append(_weighted(range_four))
        if len(bodies) != days:
            return None
        total = sum(ranges)
        if not total:
            indexes.clear()  #: no reading: the signal needs four readings in a row
            return None
        indexes.append(sum(bodies, Fraction(0)) / total)
        return indexes[-1] - _weighted(indexes) if len(indexes) == len(WEIGHTS) else None

    return gap


def _volume_average(days: deque[tuple[Decimal, Decimal]]) -> Decimal | None:
    """The volume-weighted average close, None till the days are full or if none has volume."""
    total = sum((volume for _, volume in days), Decimal(0))
    if len(days) != days.maxlen or not total:
        return None
    return sum((close * volume for close, volume in days), Decimal(0)) / total


def _volume_macd(fast: int, slow: int, signal: int) -> Callable[[Bar], Gap]:
    """The volume-weighted MACD, PDF page 535: the `fast` average less the `slow` one, against
    its signal line, smoothed as the desk's MACD smooths its own."""
    quick: deque[tuple[Decimal, Decimal]] = deque(maxlen=fast)
    slower: deque[tuple[Decimal, Decimal]] = deque(maxlen=slow)
    smoothed = _Exponential(signal)

    def gap(bar: Bar) -> Gap:
        day = (bar.close, Decimal(bar.volume))
        quick.append(day)
        slower.append(day)
        near, far = _volume_average(quick), _volume_average(slower)
        if near is None or far is None:
            return None
        line = smoothed.add(near - far)
        return None if line is None else near - far - line

    return gap


def _forecast(days: int, average: int) -> Callable[[Bar], Gap]:
    """Chande's Forecast Oscillator against zero: each close less today's value of the least
    squares line through the last `days`, as a share of that close, summed over `average` days."""
    closes: deque[Fraction] = deque(maxlen=days)
    gaps: deque[Fraction] = deque(maxlen=average)

    def gap(bar: Bar) -> Gap:
        close = Fraction(bar.close)
        closes.append(close)
        if len(closes) != days:
            return None
        middle = Fraction(days - 1, 2)
        steps = [n - middle for n in range(days)]
        lean = sum((s * c for s, c in zip(steps, closes, strict=True)), Fraction(0))
        slope = lean / sum(s * s for s in steps)
        gaps.append((close - sum(closes, Fraction(0)) / days - slope * middle) / close)
        #: the total's sign is the average's
        return sum(gaps, Fraction(0)) if len(gaps) == average else None

    return gap


CROSSING_BLOCKS = {
    name: Spot(kind, partial(Crossing, measure, tie, under), dict.fromkeys(numbers, DAYS_RANGE))
    for over, below, measure, numbers, tie in (
        (
            *("short_average_crosses_over", "short_average_crosses_under"),
            *(_averages, ("short", "long"), Decimal(0)),
        ),
        (
            *("qstick_crosses_over_average", "qstick_crosses_under_average"),
            *(_qstick, ("days", "signal"), Decimal(0)),
        ),
        (
            *("trix_crosses_over_signal", "trix_crosses_under_signal"),
            *(_trix, ("days", "signal"), TIE),
        ),
        (
            *("vigor_crosses_over_signal", "vigor_crosses_under_signal"),
            *(_vigor, ("days",), Decimal(0)),
        ),
        (
            *("volume_macd_crosses_over_signal", "volume_macd_crosses_under_signal"),
            *(_volume_macd, ("fast", "slow", "signal"), TIE),
        ),
        (
            *("forecast_gap_crosses_over_zero", "forecast_gap_crosses_under_zero"),
            *(_forecast, ("days", "average"), Decimal(0)),
        ),
    )
    for name, kind, under in ((over, Kind.ENTRY, False), (below, Kind.EXIT, True))
}
