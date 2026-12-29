"""The finds of every line the search walks are judged, his held lines included."""

from decimal import Decimal
from pathlib import Path

import pytest
from test_lab_grid_queue import _days, _plant
from test_strategy import _walk

from desk.lines import Line
from desk.store import Bar
from lab import grid_queue, grid_search, universe

HELD = next(each for each in universe.WATCHLIST if each not in universe.UNIVERSE)
BOTH = next(each for each in universe.WATCHLIST if each in universe.UNIVERSE)


def test_the_kept_results_of_a_held_line_off_the_research_list_are_judged(tmp_path: Path) -> None:
    """RB-828: the grind walks his held lines first; a file of one that is not on the research
    list is judged like any other, never refused. A line of neither list still is, by name."""
    walk = _walk(3, 400)
    folder = tmp_path / "grind"
    folder.mkdir()
    kept = folder / f"ema_cross-{HELD.venue}-{HELD.symbol}.jsonl"
    grid_search.search("ema_cross", walk, ((5, 21), (9, 21), (12, 50)), kept)
    stray = folder / "ema_cross-LSE-NOSUCH.jsonl"
    stray.write_bytes(kept.read_bytes())
    refused = grid_queue.judge_kept(folder, lambda _: walk, tmp_path / grid_queue.WAITING_FILE)
    assert list(refused) == [stray.name] and "no line" in refused[stray.name]


@pytest.mark.parametrize("line", [HELD, BOTH], ids=["held", "both lists"])
def test_a_find_on_a_held_line_joins_the_list_once(tmp_path: Path, line: Line) -> None:
    """A held line, on the research list or not, is listed once, and once still on a second run."""
    flat = Decimal(100)
    bars = [Bar(day, flat, flat, flat, flat, 1000) for day in _days(1500)]
    _plant(tmp_path, bars, line=line.symbol)
    for planted in tmp_path.glob("*.jsonl"):
        planted.rename(tmp_path / planted.name.replace("-LSE-", f"-{line.venue}-"))
    path = tmp_path / grid_queue.WAITING_FILE
    for _ in range(2):
        assert grid_queue.judge_kept(tmp_path, lambda _: bars, path) == {}
    finds = grid_queue.waiting(path)
    assert finds and len(set(finds)) == len(finds)
    assert {each.line for each in finds} == {f"{line.venue}-{line.symbol}"}
