"""Known answers for the opening-range search as the walk makes it."""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars as store
from desk.spans import Timed
from lab import grid_combo_search, grid_mtf_search, grid_orb_search, grid_walk, grind, universe
from lab.grid_search import LEG
from lab.presets import STOP_BLOCKS


def _bar(day: int, at: int, close: str, high: str, low: str) -> Timed:
    """One quarter hour of a London December session."""
    start = datetime(2024, 12, day, 8, tzinfo=UTC) + timedelta(minutes=15 * at)
    return Timed("15m", start, Decimal(close), Decimal(high), Decimal(low), Decimal(close), 1000)


def test_the_walk_searches_each_lines_opening_ranges_under_his_three_stops(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One breakout on one line: three ranges by three stops, one trade each."""
    line = next(each for each in universe.UNIVERSE if each.symbol == "VUSA")
    bars = []
    for day in (2, 3, 4, 5, 6, 9, 10, 11):
        for at in range(8):
            up = day > 9 or (day == 9 and at >= 4)
            prices = ("103", "103.5", "102.5") if up else ("100", "101", "99")
            bars.append(_bar(day, at, *prices))
    monkeypatch.setattr(store, "timed", lambda *asked: bars if asked[2] == "15m" else [])
    monkeypatch.setattr(grind, "order", lambda _: (line,))
    monkeypatch.setattr(grid_mtf_search, "main", lambda *_: 0)
    monkeypatch.setattr(grid_combo_search, "main", lambda *_: 0)

    assert grid_walk.main(["1"], {"KESTREL2_DATA": str(tmp_path)}) == 0

    kept = tmp_path / "grid_search" / f"opening-range-{line.venue}-VUSA.jsonl"
    rows = [json.loads(each) for each in kept.read_text("utf-8").splitlines()]
    assert len(rows) == 3 * len(STOP_BLOCKS) == 9
    assert {row["minutes"] for row in rows} == {15, 30, 60}
    assert len({row["stop"] for row in rows}) == 3
    assert [row["trades"] for row in rows] == [1] * 9


def test_a_half_days_buy_is_sold_at_its_last_bars_open_and_no_prices_is_told(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Christmas Eve shuts at 12:30: bought at 100.5, sold at 101 that day, both legs paid."""
    bars = [_bar(24, at, "100", "101", "99") for at in range(18)]
    bars[4] = _bar(24, 4, "102", "102", "100")
    bars[5] = _bar(24, 5, "100.5", "102", "100")
    bars[17] = replace(_bar(24, 17, "101", "102", "100"), close=Decimal(100))
    found = grid_orb_search.search("LSE", bars)[0]
    assert found.trades == 1
    assert found.gain == pytest.approx((1 - LEG) ** 2 * 101 / 100.5 - 1)
    monkeypatch.setattr(store, "timed", lambda *_: [])
    with pytest.raises(ValueError, match="VUSA: no quarter-hour prices"):
        grid_orb_search.main(["VUSA"], {"KESTREL2_DATA": str(tmp_path)})
    one = Decimal(1)
    later = Timed("15m", datetime(2099, 1, 2, 8, tzinfo=UTC), one, one, one, one, 1)
    with pytest.raises(ValueError, match="sealed"):
        grid_orb_search.search("LSE", [later])


def test_the_sale_is_timed_by_the_scheduled_close_and_no_range_means_no_buy() -> None:
    """Prices that stop at 10:00 cannot be foreseen: sold at the next stored open, 90. With only
    the bar before 16:15 missing, sold at 16:15's open. A day first seen at 09:00 buys nothing."""
    bars = [_bar(2, at, "100", "101", "99") for at in range(8)]
    bars[4] = _bar(2, 4, "102", "102", "100")
    bars[5] = _bar(2, 5, "100.5", "102", "100")
    next_day = [_bar(3, at, "90", "91", "89") for at in range(8)]
    found = grid_orb_search.search("LSE", bars + next_day)[0]
    assert found.trades == 1
    assert found.gain == pytest.approx((1 - LEG) ** 2 * 90 / 100.5 - 1)
    whole = bars + [_bar(2, at, "100", "101", "99") for at in range(8, 32)]
    whole.append(_bar(2, 33, "101", "102", "100"))
    found = grid_orb_search.search("LSE", whole + next_day)[0]
    assert found.gain == pytest.approx((1 - LEG) ** 2 * 101 / 100.5 - 1)
    late = [_bar(2, at, "100", "101", "99") for at in range(4, 10)]
    assert {row.trades for row in grid_orb_search.search("LSE", late)} == {0}
