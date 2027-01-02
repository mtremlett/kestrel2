"""block_own_forecast - Chande's Forecast Oscillator as Kaufman prints it: each day's close less
the value today of the least squares line through the last `days` closes, as a share of that close,
and the plain average of the last `average` of these gaps. A buy as it crosses over zero, a sale as
it crosses under. Equal has not crossed, and one already over, or under, when first known is no
crossing. Exact fractions, never rounded, so a close on its line has no gap at all."""

from __future__ import annotations

from collections import deque
from fractions import Fraction
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class ForecastCross(Block):
    """Fires on the bar the average gap crosses over zero, or, `under`, under it."""

    def __init__(self, days: int, average: int, under: bool = False) -> None:
        self._closes: deque[Fraction] = deque(maxlen=days)
        self._gaps: deque[Fraction] = deque(maxlen=average)
        self._side = -1 if under else 1
        self._last: int | None = None  #: the side last strictly on, 0 never yet, None not known

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        close = Fraction(bar.close)
        self._closes.append(close)
        count = len(self._closes)
        if count != self._closes.maxlen:
            return False
        middle = Fraction(count - 1, 2)
        steps = [n - middle for n in range(count)]
        lean = sum((s * c for s, c in zip(steps, self._closes, strict=True)), Fraction(0))
        slope = lean / sum(s * s for s in steps)
        line = sum(self._closes, Fraction(0)) / count + slope * middle
        self._gaps.append((close - line) / close)
        if len(self._gaps) != self._gaps.maxlen:
            return False
        total = sum(self._gaps)  #: its sign is the average's
        side = (total > 0) - (total < 0)
        crossed = self._last is not None and side == self._side != self._last
        self._last = side or self._last or 0
        return crossed


FORECAST_BLOCKS = {
    name: Spot(kind, make, {"days": DAYS_RANGE, "average": DAYS_RANGE})
    for name, kind, make in (
        ("forecast_gap_crosses_over_zero", Kind.ENTRY, ForecastCross),
        ("forecast_gap_crosses_under_zero", Kind.EXIT, partial(ForecastCross, under=True)),
    )
}
