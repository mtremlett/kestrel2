"""His z-score mean reversion on whole arrays, in its own module, as the lab's blocks (RB-825)."""

from collections.abc import Sequence
from decimal import Decimal

import numpy as np
from test_strategy import _walk

from desk.store import Bar
from lab.blocks import BLOCKS
from lab.grid_zscore import family

#: (length, z under which to buy, z over which to sell): his 20-120, -2.5 to -0.5, 0 or 0.5.
SETTINGS = (
    (20, Decimal("2.5"), Decimal(0)),
    (20, Decimal(1), Decimal("0.5")),
    (40, Decimal("1.5"), Decimal(0)),
    (60, Decimal("0.5"), Decimal("0.5")),
)
CUTS = (300, 777, 1200)


def _blocks(bars: Sequence[Bar], n: int, z_in: Decimal, z_out: Decimal) -> list[bool]:
    """In the market after each bar by the lab's own z-score blocks, a bar at a time."""
    entry = BLOCKS["zscore_under"].make(n=n, z=z_in)
    leave = BLOCKS["zscore_over"].make(n=n, z=z_out)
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


def test_his_z_score_family_in_its_own_module_holds_the_labs_blocks() -> None:
    """Re-cut of grid-z-score-family-on-whole-arrays: no import of the fast engine is needed."""
    answered = cases = 0
    for seed in (3, 7):
        bars = _walk(seed, 1200)
        close = np.array([float(b.close) for b in bars])
        whole = family(close, SETTINGS)
        for row, (n, z_in, z_out) in enumerate(SETTINGS):
            expected = _blocks(bars, n, z_in, z_out)
            assert any(expected), (seed, n, z_in, z_out)
            for cut in CUTS:
                cases += 1
                enter, stay, unsure = family(close[:cut], [SETTINGS[row]])
                assert enter.shape == stay.shape == unsure.shape == (1, cut)
                assert enter.dtype == stay.dtype == unsure.dtype == bool
                assert [a[0].tolist() for a in (enter, stay, unsure)] == [
                    a[row, :cut].tolist() for a in whole
                ], f"walk {seed}, {n}, cut {cut}: an earlier answer moved with later bars"
                first = int(unsure[0].argmax()) if unsure[0].any() else cut
                answered += first == cut
                where = f"walk {seed}, {n}, cut {cut}"
                assert _held(enter[0], stay[0])[:first] == expected[:first], where
    assert answered * 2 >= cases
