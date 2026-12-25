"""The fast engine's z-score rule holds what the lab's own z-score blocks hold."""

from collections.abc import Sequence
from decimal import Decimal

import pytest
from test_strategy import _walk

from desk.store import Bar
from lab import grid
from lab.block_oscillators import ZScore

#: Length, in under this many deviations, out over this many: each trades on both walks.
SETTINGS = (
    (20, Decimal("-2"), Decimal("0")),
    (20, Decimal("-1"), Decimal("0.5")),
    (60, Decimal("-1.5"), Decimal("0")),
    (40, Decimal("-0.5"), Decimal("0")),
    (30, Decimal("1"), Decimal("-0.5")),
)
CUTS = (300, 777, 1200)


def _slow(bars: Sequence[Bar], n: int, entry: Decimal, leave: Decimal) -> list[bool]:
    """In the market after each bar by the lab's own z-score blocks, a bar at a time."""
    buy, sell = ZScore(n, -entry, over=False), ZScore(n, leave, over=True)
    holding, out = False, []
    for bar in bars:
        low, high = buy.see(bar, holding), sell.see(bar, holding)
        holding = (holding and not high) or (not holding and low)
        out.append(holding)
    return out


def test_the_z_score_family_on_whole_arrays_holds_what_the_labs_z_score_blocks_hold() -> None:
    for seed in (3, 7):
        bars = _walk(seed, 1200)
        for n, entry, leave in SETTINGS:  #: both signs of each level: the blocks square it
            expected = _slow(bars, n, entry, leave)
            assert any(expected), f"{n} {entry} {leave} never trades on walk {seed}"
            for cut in CUTS:
                found = grid.z_score(grid.prices(bars[:cut]), n, entry, leave)
                assert found.tolist() == expected[:cut], f"{n} {entry} {leave}, {seed}, {cut}"


def _bars(closes: Sequence[str]) -> list[Bar]:
    """One bar a day at each close, open to close the same."""
    days = [bar.day for bar in _walk(3, len(closes))]
    return [Bar(d, *(Decimal(c),) * 4, 1) for d, c in zip(days, closes, strict=True)]


def test_a_z_score_exactly_on_its_level_is_not_beyond_it_or_is_refused_on_long_prices() -> None:
    ties = _bars(["10", "9", "11", "10", "12", "8"])  #: every 2-bar window exactly z = +1 or -1
    found = grid.z_score(grid.prices(ties), 2, Decimal(-1), Decimal(1))
    assert found.tolist() == _slow(ties, 2, Decimal(-1), Decimal(1)) == [False] * 6
    steps = ["4503.599627370497"] * 10 + ["4503.599597370496"] * 10  #: each window exactly z = -1
    for n in (20, 2):
        with pytest.raises(grid.TooClose, match="floating point"):
            grid.z_score(
                grid.prices(_bars(steps[10 - n // 2 : 10 + n // 2])), n, Decimal(-1), Decimal(0)
            )
    wide = [str(2**38 + 1)] + [str(2**38)] * (2**15 - 1)  #: whole, but its sum past exact
    with pytest.raises(grid.TooClose, match="floating point"):
        grid.z_score(grid.prices(_bars(wide)), len(wide), Decimal(0), Decimal(0))
