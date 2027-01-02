"""block_own_near_high - the old house code's switch on the year's high (g723): H is the highest
high of the last `n` bars, today's in. The buy fires on a close at or over 100 - `pct` hundredths
of H; the sell on a close under 100 - `pct` hundredths of it. Both are silent until `n` bars are
seen. Exact decimals, never rounded."""

from __future__ import annotations

from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Kind, Param, Spot
from lab.block_last_bars import LastBars


def _near(bars: list[Bar], pct: int, under: bool, **_days: int) -> bool:
    """Whether the close is within `pct` per cent of the `n`-bar high, or, `under`, is not."""
    share = Decimal(100 - pct) / 100
    return (bars[-1].close >= share * max(bar.high for bar in bars)) != under


_N_PCT = {"n": DAYS_RANGE, "pct": Param(int, 1, 50)}
_CLOSE_NEAR = partial(LastBars, partial(_near, under=False), "n")
_CLOSE_FAR = partial(LastBars, partial(_near, under=True), "n")
NEAR_HIGH_BLOCKS = {
    "close_near_year_high": Spot(Kind.ENTRY, _CLOSE_NEAR, _N_PCT),
    "close_far_under_year_high": Spot(Kind.EXIT, _CLOSE_FAR, _N_PCT),
}
