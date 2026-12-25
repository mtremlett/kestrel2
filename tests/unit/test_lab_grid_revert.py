"""The fast engine's z-score rule holds what the lab's own z-score blocks hold."""

from collections.abc import Sequence
from decimal import Decimal

from test_strategy import _walk

from desk.store import Bar
from lab import grid, grid_revert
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
    answered = cases = 0
    for seed in (3, 7):
        bars = _walk(seed, 1200)
        for n, entry, leave in SETTINGS:
            expected = _slow(bars, n, entry, leave)
            assert any(expected), f"{n} {entry} {leave} never trades on walk {seed}"
            for cut in CUTS:
                cases += 1
                try:
                    found = grid_revert.z_score(grid.prices(bars[:cut]), n, entry, leave)
                except grid.TooClose:
                    continue
                answered += 1
                assert found.tolist() == expected[:cut], f"{n} {entry} {leave}, {seed}, {cut}"
    assert answered * 2 >= cases
