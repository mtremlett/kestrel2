"""The opening-range breakout on whole arrays holds the plain walk and is out by every close."""

import numpy as np
import pytest

from lab.grid_orb import opening_range_in

_SESSION = 390


def _plain_walk(
    highs: list[float],
    closes: list[float],
    days: list[int],
    minutes: list[int],
    bar: int,
    opening: int,
) -> list[bool]:
    """Walk the rule one bar at a time: range high, first close above it, out at the last bar."""
    held = [False] * len(highs)
    day, top, inside = -1, float("-inf"), False
    for at in range(len(highs)):
        if days[at] != day:
            day, top, inside = days[at], float("-inf"), False
        if minutes[at] + bar <= opening:
            top = max(top, highs[at])
            continue
        if not inside and closes[at] > top:
            inside = True
        if minutes[at] + bar >= _SESSION:
            inside = False
        held[at] = inside
    return held


def test_the_opening_range_breakout_holds_the_plain_walk_is_out_by_every_close_and_refuses_a_part_bar_range(  # noqa: E501 - the check is named by the card
) -> None:
    """Three ranges on forty days of five-minute bars hold the plain walk; part-bar ranges raise."""
    bar, per_day, day_count = 5, _SESSION // 5, 40
    rng = np.random.default_rng(833)
    closes = 100.0 + np.cumsum(rng.normal(0.0, 0.1, size=per_day * day_count)).round(2)
    highs = closes + rng.uniform(0.0, 0.05, size=closes.size).round(2)
    days = np.repeat(np.arange(day_count), per_day)
    minutes = np.tile(np.arange(per_day) * bar, day_count)
    ranges = np.array([15, 30, 60])
    whole = opening_range_in(highs, closes, days, minutes, bar, _SESSION, ranges)
    assert whole.shape == (closes.size, 3)
    for column, opening in enumerate(ranges.tolist()):
        plain = _plain_walk(
            highs.tolist(), closes.tolist(), days.tolist(), minutes.tolist(), bar, opening
        )
        assert whole[:, column].tolist() == plain, opening
        assert whole[:, column].any(), opening
    assert not whole[minutes + bar >= _SESSION].any()
    cut = per_day * 17 + 41
    part = opening_range_in(
        highs[:cut], closes[:cut], days[:cut], minutes[:cut], bar, _SESSION, ranges
    )
    assert (part == whole[:cut]).all()
    with pytest.raises(ValueError, match="30"):
        opening_range_in(
            highs[:12], closes[:12], days[:12] * 0, minutes[:12] * 12, 60, _SESSION, np.array([30])
        )
    with pytest.raises(ValueError, match="15"):
        opening_range_in(
            highs[:3], closes[:3], np.arange(3), minutes[:3] * 0, _SESSION, _SESSION, np.array([15])
        )
