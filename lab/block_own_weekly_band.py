"""block_own_weekly_band - the weekly 200 and 38 day rule of g1968's page (odin on ProRealCode,
17 April 2018) as two parts for weekly bars: a buy while the plain mean of the last `short` closes
is over that of the last `long` by more than `pct` per cent of it, and a sell while it is under by
more than as much; on a line is not across it. Silent until `long` bars are seen. Exact decimals."""

from __future__ import annotations

from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Kind, Param, Spot
from lab.block_last_bars import LastBars


def _clear(bars: list[Bar], short: int, long: int, pct: int, side: int) -> bool:
    """Whether the short average is clear over the long one (`side` 1) or clear under it (-1)."""
    closes = [bar.close for bar in bars]
    #: the two means cross-multiplied, so that nothing is divided
    gap = sum(closes[-short:]) * long * 100 - sum(closes) * short * (100 + side * pct)
    return gap * side > 0


_WEEKS_AND_BAND = {"short": DAYS_RANGE, "long": DAYS_RANGE, "pct": Param(int, 1, 50)}
_CLEAR_OVER = partial(LastBars, partial(_clear, side=1), "long")
_CLEAR_UNDER = partial(LastBars, partial(_clear, side=-1), "long")
WEEKLY_BAND_BLOCKS = {
    "average_clear_over_average": Spot(Kind.ENTRY, _CLEAR_OVER, _WEEKS_AND_BAND),
    "average_clear_under_average": Spot(Kind.EXIT, _CLEAR_UNDER, _WEEKS_AND_BAND),
}
