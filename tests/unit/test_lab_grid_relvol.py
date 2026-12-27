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
