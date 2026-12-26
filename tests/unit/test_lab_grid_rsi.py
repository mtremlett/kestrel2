from collections.abc import Sequence

from test_strategy import _walk

from desk.store import Bar
from lab import grid, grid_rsi
from lab.block_oscillators import RsiOver, RsiUnder, Unsure

#: RSI length, oversold, overbought: each trades on both walks.
SETTINGS = ((14, 30, 70), (5, 20, 80), (21, 40, 60), (55, 40, 60))
CUTS = (300, 777, 1200)


def _slow(bars: Sequence[Bar], n: int, oversold: int, overbought: int) -> list[bool]:
    """In the market after each bar by the lab's own RSI blocks, a bar at a time."""
    buy, sell, holding, out = RsiUnder(n, oversold), RsiOver(n, overbought), False, []
    for bar in bars:
        low, high = buy.see(bar, holding), sell.see(bar, holding)
        holding = (holding and not high) or (not holding and low)
        out.append(holding)
    return out


def test_the_rsi_range_family_on_whole_arrays_holds_what_the_labs_rsi_blocks_hold() -> None:
    answered = cases = 0
    for seed in (3, 7):
        bars = _walk(seed, 1200)
        for n, oversold, overbought in SETTINGS:
            try:
                expected = _slow(bars, n, oversold, overbought)
            except Unsure:
                continue
            assert any(expected), f"{n} {oversold} {overbought} never trades on walk {seed}"
            for cut in CUTS:
                cases += 1
                try:
                    found = grid_rsi.rsi_range(grid.prices(bars[:cut]), n, oversold, overbought)
                except grid.TooClose:
                    continue
                answered += 1
                assert found.tolist() == expected[:cut], f"{n} {oversold} {overbought}, {cut}"
    assert cases and answered * 2 >= cases
