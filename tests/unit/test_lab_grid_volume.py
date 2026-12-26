"""On-balance volume trend on whole arrays against a plain walk, bad volume refused (RB-833)."""

from fractions import Fraction

import numpy as np
import pytest
from numpy.typing import NDArray

from lab.grid_volume import VolumeRefused, obv_held

LENGTHS = [5, 21, 50, 120, 201]


def _walk() -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    rng = np.random.default_rng(8331)
    close = (20000 + np.cumsum(rng.integers(-150, 151, 1200))).astype(np.float64)
    volume = rng.integers(1000, 90000, 1200).astype(np.float64)
    return close, volume


def _plain(
    close: NDArray[np.float64], volume: NDArray[np.float64], length: int
) -> list[bool | None]:
    alpha = Fraction(2, length + 1)
    obv = Fraction(0)
    ema = Fraction(0)
    out: list[bool | None] = []
    for t in range(len(close)):
        if t:
            sign = int(close[t] > close[t - 1]) - int(close[t] < close[t - 1])
            obv += sign * Fraction(int(volume[t]))
        ema = obv if t == 0 else ema + alpha * (obv - ema)
        clear = abs(obv - ema) > Fraction(1, 10**6) * max(Fraction(1), abs(obv))
        out.append((t >= length - 1 and obv > ema) if clear or t < length - 1 else None)
    return out


def test_obv_trend_on_whole_arrays_holds_the_plain_walk_and_refuses_bad_volume_by_name() -> None:
    """Each length holds the plain walk on clear bars, reads no later bar, refuses bad volume."""
    close, volume = _walk()
    fast = obv_held("TEST.L", close, volume, LENGTHS)
    assert fast.shape == (len(LENGTHS), len(close))
    for row, length in enumerate(LENGTHS):
        plain = _plain(close, volume, length)
        assert True in plain and False in plain, length
        assert all(
            p is None or bool(f) == p for f, p in zip(fast[row], plain, strict=False)
        ), length
    for cut in (300, 777):
        cut_fast = obv_held("TEST.L", close[:cut], volume[:cut], LENGTHS)
        assert cut_fast.tolist() == fast[:, :cut].tolist(), cut
    for bad in (np.nan, -5.0):
        spoilt = volume.copy()
        spoilt[600] = bad
        with pytest.raises(VolumeRefused, match="TEST.L"):
            obv_held("TEST.L", close, spoilt, LENGTHS)
