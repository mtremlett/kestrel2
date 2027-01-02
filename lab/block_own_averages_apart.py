"""block_own_averages_apart - RP109's page as two parts for weekly bars: a buy while the plain
mean of the last `short` closes is under that of the last `long`, a sale once it is level or over.
Both are silent until `long` bars are seen. Exact decimals, never rounded."""

from __future__ import annotations

from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Kind, Spot
from lab.block_last_bars import LastBars


def _apart(bars: list[Bar], short: int, long: int, back: bool) -> bool:
    """Whether the short average is under the long one, or, `back`, is not."""
    closes = [bar.close for bar in bars]
    #: the two means cross-multiplied, so that nothing is divided
    return (sum(closes[-short:]) * long < sum(closes) * short) != back


_TWO_LENGTHS = {"short": DAYS_RANGE, "long": DAYS_RANGE}
_SHORT_UNDER = partial(LastBars, partial(_apart, back=False), "long")
_SHORT_BACK = partial(LastBars, partial(_apart, back=True), "long")
AVERAGES_APART_BLOCKS = {
    "short_average_under_long": Spot(Kind.ENTRY, _SHORT_UNDER, _TWO_LENGTHS),
    "short_average_back_to_long": Spot(Kind.EXIT, _SHORT_BACK, _TWO_LENGTHS),
}
