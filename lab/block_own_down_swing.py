"""block_own_down_swing - the old house code's breakout on down-day swings (g590): a down day
closes under its open, its swing the high less the open. A bar's trigger is its open plus `k`
times the mean swing of the last `n` down days before it, none while fewer are seen."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from desk.strategy import ZERO
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot


class DownSwingBreakout(Block):
    """Fires on a high at or over the bar's trigger, or (`sell`) on an open over the close of the
    latest bar before it whose high reached its own trigger. Exact decimals, never rounded."""

    def __init__(self, n: int, k: Decimal, sell: bool = False) -> None:
        self._swings: deque[Decimal] = deque(maxlen=n)
        self._k, self._sell = k, sell
        self._mark: Decimal | None = None  #: the close of the latest bar that reached its trigger

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        swings, mark = self._swings, self._mark
        full = len(swings) == swings.maxlen
        reached = full and bar.high >= bar.open + self._k * sum(swings, ZERO) / len(swings)
        if reached:
            self._mark = bar.close
        if bar.close < bar.open:
            swings.append(bar.high - bar.open)
        return (mark is not None and bar.open > mark) if self._sell else reached


_N_K = {"n": DAYS_RANGE, "k": Param(Decimal, 1, 10)}
DOWN_SWING_BLOCKS = {
    "high_clears_down_swings": Spot(Kind.ENTRY, DownSwingBreakout, _N_K),
    "open_over_swing_mark": Spot(Kind.EXIT, partial(DownSwingBreakout, sell=True), _N_K),
}
