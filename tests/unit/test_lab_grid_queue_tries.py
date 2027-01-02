"""A listed find carries every try of the search."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from test_lab_grid_queue import FAMILY, _days, _plant

from desk.store import Bar
from lab import grid_queue
from lab.grid_finds import Found, Kind


def test_a_listed_find_carries_every_try_of_the_search_and_its_count_rises(
    tmp_path: Path,
) -> None:
    """One file, 15 tries; a second line searched, the same find is listed once with 30, and a
    find put on by another search carries the 30 too."""
    flat = Decimal(100)
    bars = [Bar(d, flat, flat, flat, flat, 1000) for d in _days(1500)]
    folder, path = tmp_path / "grind", tmp_path / grid_queue.WAITING_FILE
    _plant(folder, bars)
    grid_queue.judge_kept(folder, lambda _line: bars, path)
    assert [e.tries for e in grid_queue.waiting(path)] == [15]
    _plant(folder, bars, later_21_earns=False, line="ISF")
    grid_queue.judge_kept(folder, lambda _line: bars, path)
    first = grid_queue.Entry(FAMILY, (21,), "LSE-VUSA", "daily", "fixed", 30)
    assert grid_queue.waiting(path) == (first,)
    pooled = {"family": "ema_cross", "line": "pooled uk", "timeframe": "daily", "stop": "trail"}
    grid_queue.add(path, Found(Kind.FIND, (5, 25), "pooled"), tries=9, **pooled)
    assert [e.tries for e in grid_queue.waiting(path)] == [30, 30]
    #: a count above the search's own stands beside it, and both become one when the search passes
    alone = {"family": FAMILY, "line": "LSE-VUSA", "timeframe": "daily", "stop": "fixed"}
    grid_queue.add(path, Found(Kind.FIND, (21,), "again"), tries=40, **alone)
    assert [e.tries for e in grid_queue.waiting(path)] == [30, 40, 30]
    _plant(folder, bars, later_21_earns=False, line="VUKE")
    grid_queue.judge_kept(folder, lambda _line: bars, path)
    assert [e.tries for e in grid_queue.waiting(path)] == [45, 45]
