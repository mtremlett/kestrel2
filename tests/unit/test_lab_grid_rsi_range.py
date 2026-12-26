"""His RSI range rule on whole arrays, in its own module, as the lab's RSI blocks (RB-826)."""

from collections.abc import Sequence

import numpy as np
import pytest
from test_strategy import _walk

from desk.store import Bar
from lab.blocks import BLOCKS
from lab.grid_rsi_range import family

#: (RSI length, oversold to buy under, overbought to sell over): his 5 to 55, 1 to 40, 60 to 90.
SETTINGS = ((5, 10, 90), (14, 30, 70), (30, 40, 60), (55, 40, 60))
CUTS = (300, 777, 1200)


def _blocks(bars: Sequence[Bar], n: int, under: int, over: int) -> list[bool]:
    """In the market after each bar by the lab's own RSI under and over blocks, a bar at a time."""
    entry, leave = BLOCKS["rsi_under"].make(n=n, pct=under), BLOCKS["rsi_over"].make(n=n, pct=over)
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


def test_his_rsi_range_family_in_its_own_module_holds_the_labs_blocks() -> None:
    """Re-cut of grid-rsi-range-family-on-whole-arrays: no import of the fast engine is needed."""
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


def test_a_setting_out_of_range_is_refused_by_name() -> None:
    """A length under 1 or a level off 1 to 99 raises, never answers."""
    with pytest.raises(ValueError, match="out of range"):
        family(np.array([1.0, 2.0]), [(0, 30, 70)])
