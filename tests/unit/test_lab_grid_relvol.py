"""His relative-volume breakout on the fast engine, held to a plain walk (RB-833)."""

import random
from collections.abc import Sequence
from dataclasses import replace
from decimal import Decimal

import pytest
from test_strategy import _walk

from desk.store import Bar
from lab import grid_relvol

#: (bars of the volume mean, the multiple, bars of the high): his 10 to 50, 1.5 to 3, 10 to 80.
SETTINGS = (
    (10, Decimal("1.5"), 10),
    (10, Decimal(2), 80),
    (50, Decimal(3), 10),
    (50, Decimal("1.5"), 80),
    (20, Decimal(2), 20),
    (10, Decimal(3), 40),
)
CUTS = (300, 777, 1200)


def _bars() -> list[Bar]:
    """A planted walk with uneven volumes, a heavy day now and then, and one breakout whose volume
    is exactly twice its 20-bar mean, so not over it."""
    rng = random.Random(11)  # noqa: S311 - a repeatable test walk, not a secret
    bars = [
        replace(bar, volume=rng.randint(50, 150) * 10 * rng.choice((1, 1, 1, 1, 2, 4)))
        for bar in _walk(3, 1200)
    ]
    tie = _plain(bars, 20, Decimal(2), 20).index(True)
    bars[tie] = replace(bars[tie], volume=sum(b.volume for b in bars[tie - 20 : tie]) // 10)
    return bars


def _plain(bars: Sequence[Bar], m: int, k: Decimal, h: int) -> list[bool]:
    """Whether the rule buys on each bar, worked out one bar at a time in exact numbers."""
    out = []
    for i, bar in enumerate(bars):
        if i < max(m, h):
            out.append(False)
            continue
        mean = Decimal(sum(b.volume for b in bars[i - m : i])) / m
        high = max(b.high for b in bars[i - h : i])
        out.append(bar.volume > k * mean and bar.close > high)
    return out


def test_the_relative_volume_breakout_holds_the_plain_walk_and_refuses_missing_volume_by_name() -> (
    None
):
    """Each setting (a row) and bar (a column) says whether the rule buys there."""
    bars = _bars()
    fired = grid_relvol.rel_volume_breakout("XYZ", bars, list(SETTINGS))
    assert fired.shape == (len(SETTINGS), len(bars))
    assert fired.dtype == bool
    for row, setting in enumerate(SETTINGS):
        expected = _plain(bars, *setting)
        assert any(expected), f"{setting} never fires on the walk"
        assert fired[row].tolist() == expected, f"{setting}"
    for cut in CUTS[:-1]:
        early = grid_relvol.rel_volume_breakout("XYZ", bars[:cut], list(SETTINGS))
        assert early.tolist() == fired[:, :cut].tolist(), f"cut at {cut}"
    holed = list(bars)
    holed[500] = replace(holed[500], volume=0)
    with pytest.raises(ValueError, match="XYZ"):
        grid_relvol.rel_volume_breakout("XYZ", holed, list(SETTINGS))
