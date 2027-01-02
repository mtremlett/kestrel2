"""block_own_raw_figure - the A/D Oscillator of Waters and Williams as Kaufman prints it: a day's
raw figure is its high less its open, plus its close less its low, over twice its high less its
low. The smoothed figure begins as the first raw one and moves `smooth` per cent of the way to
each new one. A buy as it crosses under `level` per cent, a sale as it crosses over; exactly on
the level is not past it, one already past on the first day is no crossing, and a day of one
price has no figure and is passed over."""

from __future__ import annotations

from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import Block, Kind, Param, Spot


class RawFigureCross(Block):
    """Fires on the bar the smoothed figure crosses under the level, or, `over`, over it."""

    def __init__(self, smooth: int, level: int, over: bool = False) -> None:
        self._share, self._level = Decimal(smooth) / 100, Decimal(level) / 100
        self._over = over
        self._value: Decimal | None = None  #: None till a day has had a figure

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        if bar.high == bar.low:
            return False
        raw = (bar.high - bar.open + bar.close - bar.low) / (2 * (bar.high - bar.low))
        before = self._value
        now = raw if before is None else before + self._share * (raw - before)
        self._value = now
        return before is not None and self._past(now) and not self._past(before)

    def _past(self, value: Decimal) -> bool:
        return value > self._level if self._over else value < self._level


RAW_FIGURE_BLOCKS = {
    name: Spot(kind, make, {"smooth": Param(int, 1, 100), "level": Param(int, 1, 99)})
    for name, kind, make in (
        ("raw_figure_crosses_under", Kind.ENTRY, RawFigureCross),
        ("raw_figure_crosses_over", Kind.EXIT, partial(RawFigureCross, over=True)),
    )
}
