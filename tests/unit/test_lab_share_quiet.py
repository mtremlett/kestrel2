"""The quiet spell of a single share: depth, narrowing and dry volume on a made-up base."""

from __future__ import annotations

import pytest


def test_a_bases_depth_narrowing_and_dry_volume_are_known_and_no_later_bar_moves_them() -> None:
    """Sixty sessions: a spike high of 120 in the look-back, the last five narrow and thin."""
    from lab.share_quiet import spell  # the module the card adds

    high, low, close, volume = [101.0] * 60, [99.0] * 60, [100.0] * 60, [1000.0] * 60
    high[50] = 120.0
    for i in range(55, 60):
        high[i], low[i], close[i], volume[i] = 91.0, 90.0, 90.5, 250.0
    close[59] = 90.0
    got = spell(high, low, close, volume, day=59, back=20, recent=5)
    assert got.depth == pytest.approx(1 - 90 / 120)
    assert got.shrink == pytest.approx(1 / 2.7)
    assert got.dry == pytest.approx(250 / 925)
    wild = ([500.0] * 10, [1.0] * 10, [250.0] * 10, [9e9] * 10)
    later = spell(
        *(series + extra for series, extra in zip((high, low, close, volume), wild, strict=True)),
        day=59,
        back=20,
        recent=5,
    )
    assert later == got
    with pytest.raises(ValueError, match="40 sessions"):
        spell(high[:40], low[:40], close[:40], volume[:40], day=39, back=20, recent=5)
    with pytest.raises(ValueError, match="recent span 51"):
        spell(high * 2, low * 2, close * 2, volume * 2, day=119, back=100, recent=51)
