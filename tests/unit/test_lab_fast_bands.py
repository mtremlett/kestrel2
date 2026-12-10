"""The fast engine's Bollinger-band firings against the desk's own blocks, where floating point
is weakest: the same answer bar for bar, or a refusal, never the other side of a band."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import fast, grid
from lab.blocks import BLOCKS
from lab.fast_bands import Params

#: A 15-digit price, and a spread wide enough that the close's side of the average is sure.
BASE, SPREAD = 724184308269569, 67365604
#: Each band block, the side of the average its close is planted on, and its settings.
BLOCKED: tuple[tuple[int, str, Params], ...] = (
    (1, "percent_b_over", {"n": 20, "pct": 75}),
    (-1, "percent_b_under_run", {"n": 20, "pct": 25, "run": 1}),
    (1, "close_over_band_after_squeeze", {"n": 20, "look": 1, "k": Decimal(1)}),
)


def test_a_close_on_its_band_at_fifteen_digit_prices_matches_the_desk_or_is_refused() -> None:
    for shift, (sign, name, params) in ((s, b) for s in (-1, 0, 1) for b in BLOCKED):
        #: ten closes a spread under, ten over, the last one deviation over (+- a unit)
        offsets = [SPREAD] + [-SPREAD] * 10 + [SPREAD] * 9 + [SPREAD + shift]
        closes = [Decimal(BASE + sign * o) for o in offsets]
        bars = [
            Bar(date(2020, 1, 1) + timedelta(n), c, c, c, c, 1000) for n, c in enumerate(closes)
        ]
        block = BLOCKS[name].make(**params)
        desk = [block.see(bar, False) for bar in bars]
        try:
            assert fast.Shared(bars).fires(name, params).tolist() == desk, (name, shift)
        except grid.TooClose:
            continue
