"""His heavy-volume rule, kept by the one file that answers it (the twin's test name stays)."""

import numpy as np
import pytest

from lab.grid_relvolume import breakout_fires


def test_the_relative_volume_breakout_holds_the_plain_walk_and_refuses_missing_volume_by_name() -> (
    None
):
    """A close over the highs before it on volume over the multiple of their mean fires, once."""
    close = np.array([1.0, 1, 1, 1, 2, 3, 3])
    high = close.copy()
    volume = np.array([10.0, 10, 10, 10, 30, 30, 10])
    got = breakout_fires("XYZ", high, close, volume, [(2, 2.0, 2)])[0]
    assert got.tolist() == [False, False, False, False, True, False, False]
    tie = volume.copy()
    tie[4] = 20.0  #: exactly twice the mean of the two bars before it: not over it
    assert not breakout_fires("XYZ", high, close, tie, [(2, 2.0, 2)])[0].any()
    for cut in (5, 6):
        early = breakout_fires("XYZ", high[:cut], close[:cut], volume[:cut], [(2, 2.0, 2)])[0]
        assert early.tolist() == got[:cut].tolist(), f"cut at {cut}"
    for bad in (np.nan, -1.0):
        with pytest.raises(ValueError, match="XYZ"):
            breakout_fires("XYZ", high, close, np.where(volume == 10, bad, volume), [(2, 2.0, 2)])


def test_every_searched_multiple_holds_an_exact_tie_through_the_cell() -> None:
    """Volume exactly at tenths/10 of the mean does not fire; a unit over does: exact walk."""
    from fractions import Fraction

    from lab import cell, grid

    steps = (12, 15, 18, 21, 24, 27, 30)
    for tenths in steps:
        for over in (0, 1):
            size, m, h = 40, 10, 10
            volume = [100.0] * size
            volume[30] = 100.0 * tenths / 10 + over
            close = [1.0] * 30 + [2.0] * 10
            c = np.array(close)
            p = grid.Prices(c, c, c, True, c, 2, np.array(volume))
            enter = cell.FAMILIES["rel_volume_breakout"](p, [(m, tenths, h)])[0][0]
            mean = Fraction(sum(Fraction(v) for v in volume[20:30]), m)
            want = Fraction(volume[30]) > Fraction(tenths, 10) * mean
            assert bool(enter[30]) == want == bool(over), f"{tenths} over {over}"


def test_the_cell_fires_where_an_exact_plain_walk_does_at_the_searched_lengths() -> None:
    """Long and short volume and high lengths, tenths multiples, 600 bars, exact fractions."""
    from fractions import Fraction

    from lab import cell, grid

    rng = np.random.default_rng(5)
    c = np.round(100 * np.exp(np.cumsum(rng.normal(0.001, 0.02, 600))), 2)
    volume = rng.integers(50, 150, 600) * np.where(rng.random(600) < 0.1, 4, 1) * 10.0
    p = grid.Prices(c, c, c, True, c, 2, volume)
    settings = [(50, 27, 60), (5, 12, 5), (30, 21, 25), (10, 15, 40)]
    enter = cell.FAMILIES["rel_volume_breakout"](p, settings)[0]
    for row, (m, tenths, h) in zip(enter, settings, strict=True):
        want = [
            t >= max(m, h)
            and Fraction(int(volume[t])) * m > Fraction(tenths, 10) * int(volume[t - m : t].sum())
            and c[t] > c[t - h : t].max()
            for t in range(600)
        ]
        assert any(want), (m, tenths, h)
        assert row.tolist() == want, (m, tenths, h)
