"""block_own_awesome - g3323's awesome oscillator: the plain average of the last `short` days'
middles (half way from low to high) against that of the last `long`. A buy while it is over, a
sell while it is under, level neither; silent till `long` days are seen. Exact decimals."""

from __future__ import annotations

from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Kind, Spot
from lab.block_last_bars import LastBars


def _apart(bars: list[Bar], short: int, long: int, side: int) -> bool:
    """Whether the short average is over the long one (`side` 1) or under it (-1)."""
    sums = [bar.high + bar.low for bar in bars]  # twice each middle
    # each sum times the other's count, so no average is ever divided out and rounded
    return side * (sum(sums[-short:]) * long - sum(sums) * short) > 0


_SHORT_AND_LONG = {"short": DAYS_RANGE, "long": DAYS_RANGE}
_MIDDLES_OVER = partial(LastBars, partial(_apart, side=1), "long")
_MIDDLES_UNDER = partial(LastBars, partial(_apart, side=-1), "long")
AWESOME_BLOCKS = {
    "short_middles_over_long": Spot(Kind.ENTRY, _MIDDLES_OVER, _SHORT_AND_LONG),
    "short_middles_under_long": Spot(Kind.EXIT, _MIDDLES_UNDER, _SHORT_AND_LONG),
}
