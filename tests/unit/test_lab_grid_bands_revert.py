"""His Bollinger band mean reversion on whole arrays, as the lab's band blocks (RB-879)."""

from collections.abc import Sequence

import numpy as np
from test_strategy import _walk

from desk.store import Bar
from lab.blocks import BLOCKS
from lab.grid_bands_revert import family

#: (band length, low %b in per cent, bars running under it, high %b in per cent over which to sell)
SETTINGS = ((10, 10, 1, 60), (20, 20, 3, 80), (30, 30, 2, 70), (40, 25, 1, 90))
CUTS = (300, 777, 1200)


def _blocks(bars: Sequence[Bar], n: int, low: int, run: int, high: int) -> list[bool]:
    """In the market after each bar by the lab's own band blocks, a bar at a time."""
    entry = BLOCKS["percent_b_under_run"].make(n=n, pct=low, run=run)
    leave = BLOCKS["percent_b_over"].make(n=n, pct=high)
    holding, out = False, []
    for bar in bars:
        enters, leaves = entry.see(bar, holding), leave.see(bar, holding)
        holding = not leaves if holding else enters
        out.append(holding)
    return out


def _held(enter: Sequence[bool], stay: Sequence[bool]) -> list[bool]:
    """The position a rule of the fast engine's shape gives."""
    holding, out = False, []
    for buy, keep in zip(enter, stay, strict=True):
        holding = bool(keep) if holding else bool(buy)
        out.append(holding)
    return out


def test_his_bollinger_mean_revert_on_whole_arrays_holds_the_labs_band_blocks_at_every_setting(  # noqa: E501 - the card's named check
) -> None:
    """Each setting holds the blocks' walk up to any unsure bar; a cut answers as the whole did."""
    answered = cases = 0
    for seed in (3, 7):
        bars = _walk(seed, 1200)
        close = np.array([float(b.close) for b in bars])
        whole = family(close, SETTINGS)
        for row, setting in enumerate(SETTINGS):
            expected = _blocks(bars, *setting)
            assert any(expected), (seed, setting)
            for cut in CUTS:
                cases += 1
                enter, stay, unsure = family(close[:cut], [setting])
                assert enter.shape == stay.shape == unsure.shape == (1, cut)
                assert enter.dtype == stay.dtype == unsure.dtype == bool
                assert [a[0].tolist() for a in (enter, stay, unsure)] == [
                    a[row, :cut].tolist() for a in whole
                ], f"walk {seed}, {setting}, cut {cut}: an earlier answer moved with later bars"
                first = int(unsure[0].argmax()) if unsure[0].any() else cut
                answered += first == cut
                where = f"walk {seed}, {setting}, cut {cut}"
                assert _held(enter[0], stay[0])[:first] == expected[:first], where
    assert answered * 2 >= cases
    flat = family(np.full(60, 5.0), SETTINGS)
    assert not flat[0].any() and flat[1].all() and not flat[2].any()
