"""The opening-range breakout on whole arrays holds the plain walk and is out by every close."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import numpy as np
import pytest

from desk.rollup import Candle
from lab import intraday
from lab.grid_orb import opening_range_in

_SESSION = 390


def _plain_walk(
    highs: list[float],
    lows: list[float],
    closes: list[float],
    days: list[int],
    minutes: list[int],
    bar: int,
    opening: int,
) -> list[bool]:
    """Walk the rule one bar at a time: range high, first close above it, out at the last bar."""
    held = [False] * len(highs)
    day, top, low, inside = -1, float("-inf"), float("inf"), False
    for at in range(len(highs)):
        if days[at] != day:
            day, top, low, inside = days[at], float("-inf"), float("inf"), False
        if minutes[at] + bar <= opening:
            top, low = max(top, highs[at]), min(low, lows[at])
            continue
        inside = closes[at] >= low if inside else closes[at] > top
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
    lows = closes - rng.uniform(0.0, 0.05, size=closes.size).round(2)
    ranges = np.array([15, 30, 60])
    whole = opening_range_in(highs, lows, closes, days, minutes, bar, _SESSION, ranges)
    assert whole.shape == (closes.size, 3)
    for column, opening in enumerate(ranges.tolist()):
        plain = _plain_walk(
            highs.tolist(),
            lows.tolist(),
            closes.tolist(),
            days.tolist(),
            minutes.tolist(),
            bar,
            opening,
        )
        assert whole[:, column].tolist() == plain, opening
        assert whole[:, column].any(), opening
    assert not whole[minutes + bar >= _SESSION].any()
    cut = per_day * 17 + 41
    part = opening_range_in(
        highs[:cut], lows[:cut], closes[:cut], days[:cut], minutes[:cut], bar, _SESSION, ranges
    )
    assert (part == whole[:cut]).all()
    with pytest.raises(ValueError, match="30"):
        opening_range_in(
            highs[:12],
            lows[:12],
            closes[:12],
            days[:12] * 0,
            minutes[:12] * 12,
            60,
            _SESSION,
            np.array([30]),
        )
    with pytest.raises(ValueError, match="15"):
        opening_range_in(
            highs[:3],
            lows[:3],
            closes[:3],
            np.arange(3),
            minutes[:3] * 0,
            _SESSION,
            _SESSION,
            np.array([15]),
        )


def test_the_fast_opening_range_breakout_sells_under_the_range_low_as_the_lab_rule_does() -> None:
    session = intraday.minutes("LSE")
    bars = session // 5
    closes: list[float] = []
    for day in range(2):
        walk = [100.0] * bars
        if day == 0:
            walk[6], walk[7], walk[8], walk[50] = 102.0, 100.0, 98.5, 102.0
        else:
            walk[10] = 102.0
        closes += walk
    highs = [101.0 if at % bars < 6 else c + 0.2 for at, c in enumerate(closes)]
    lows = [99.0 if at % bars < 6 else c - 0.2 for at, c in enumerate(closes)]
    days = [at // bars for at in range(len(closes))]
    minutes = [(at % bars) * 5 for at in range(len(closes))]
    rule, holding, lab = intraday.OpeningRangeBreakout("LSE"), False, []
    for at, close in enumerate(closes):
        start = datetime(2026, 1, 5 + days[at], 8, tzinfo=UTC) + timedelta(minutes=minutes[at])
        price = Decimal(str(close))
        top, bottom = Decimal(str(highs[at])), Decimal(str(lows[at]))
        holding = rule.step(Candle(start, price, top, bottom, price, 1000, "ibkr"), holding)
        lab.append(holding)
    assert lab[6] and lab[7] and not lab[8] and lab[50] and not lab[bars - 1]
    fast = opening_range_in(
        highs=np.array(highs),
        lows=np.array(lows),
        closes=np.array(closes),
        days=np.array(days, dtype=np.int64),
        minutes=np.array(minutes, dtype=np.int64),
        bar=5,
        session=session,
        ranges=np.array([30], dtype=np.int64),
    )
    assert fast[:, 0].tolist() == lab
