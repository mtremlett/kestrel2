"""His heavy-volume breakout on whole arrays against a plain walk, and bad volume refused."""

from __future__ import annotations

from fractions import Fraction
from typing import Any

import numpy as np
import pytest

from lab.grid_relvolume import breakout_fires

#: His volume lengths, multiples and high lengths.
SETTINGS = tuple((n, m, h) for n in (10, 20, 50) for m in ("1.5", "2", "3") for h in (10, 40, 80))


def _walk(n: int = 1200, seed: int = 11) -> tuple[Any, Any, Any]:
    """A planted walk's highs and closes in whole pence, and volumes with heavy days."""
    rng = np.random.default_rng(seed)
    close = np.round(100 * np.exp(np.cumsum(rng.normal(0.0004, 0.015, n))), 2)
    high = np.round(close + np.abs(rng.normal(0, 0.5, n)), 2)
    volume = rng.integers(50_000, 150_000, n) * np.where(rng.random(n) < 0.08, 4, 1)
    return high, close, volume.astype(float)


def _plain(high: Any, close: Any, volume: Any, n: int, mult: str, h: int) -> list[bool]:
    """The breakout one bar at a time: a close over the last h highs on heavy volume."""
    out = [False] * len(close)
    for t in range(max(n, h), len(close)):
        mean = Fraction(int(sum(volume[t - n : t])), n)
        heavy = Fraction(int(volume[t])) > Fraction(mult) * mean
        out[t] = bool(close[t] > max(high[t - h : t])) and heavy
    return out


def test_heavy_volume_breakout_on_whole_arrays_fires_where_the_plain_walk_fires_and_refuses_bad_volume_by_name() -> (  # noqa: E501
    None
):
    """Every setting fires on the plain walk's bars, cut or whole; bad volume stops the line."""
    high, close, volume = _walk()
    asked = [(n, float(m), h) for n, m, h in SETTINGS]
    whole = breakout_fires("PLANTED", high, close, volume, asked)
    assert whole.shape == (len(SETTINGS), len(close))
    for row, (n, m, h) in zip(whole, SETTINGS, strict=True):
        plain = _plain(high, close, volume, n, m, h)
        assert sum(plain) >= 2, (n, m, h)
        assert row.tolist() == plain, (n, m, h)
    for cut in (300, 777):
        early = breakout_fires("PLANTED", high[:cut], close[:cut], volume[:cut], asked)
        assert (early == whole[:, :cut]).all(), cut
    for bad in (np.nan, -1.0):
        spoilt = volume.copy()
        spoilt[500] = bad
        with pytest.raises(ValueError, match="PLANTED"):
            breakout_fires("PLANTED", high, close, spoilt, asked)
