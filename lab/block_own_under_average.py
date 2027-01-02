"""block_own_under_average - the two parts of g622's house rule (`lab.under_average`), in a file of
their own the walk finds."""

from __future__ import annotations

from decimal import Decimal

from lab.block_base import DAYS_RANGE, Kind, Param, Spot
from lab.under_average import CloseBackAtAverage, FirstCloseUnderAverage

UNDER_AVERAGE_BLOCKS = {
    "first_close_under_house_ema": Spot(
        Kind.ENTRY, FirstCloseUnderAverage, {"n": DAYS_RANGE, "pct": Param(Decimal, 1, 50)}
    ),
    "close_back_at_house_ema": Spot(Kind.EXIT, CloseBackAtAverage, {"n": DAYS_RANGE}),
}
