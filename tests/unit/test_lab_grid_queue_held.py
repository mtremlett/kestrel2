"""A find on a held line off the research list is judged and listed (RB-828)."""

from decimal import Decimal
from pathlib import Path

from test_lab_grid_queue import FAMILY, _days, _plant

from desk.store import Bar
from lab import grid_queue, universe


def test_a_find_on_a_held_line_off_the_research_list_joins_the_waiting_list(
    tmp_path: Path,
) -> None:
    """3LGO is held and not researched: its find is listed; a line of neither is refused."""
    held = next(ln for ln in universe.WATCHLIST if ln.symbol == "3LGO")
    assert held not in universe.UNIVERSE
    flat = Decimal(100)
    days = [Bar(d, flat, flat, flat, flat, 1000) for d in _days(1500)]
    folder = tmp_path / "grind"
    _plant(folder, days, line=held.symbol)
    path = tmp_path / "waiting.jsonl"

    assert grid_queue.judge_kept(folder, lambda _line: days, path) == {}
    assert [each.line for each in grid_queue.waiting(path)] == ["LSE-3LGO"]

    _plant(folder, days, line="NOPE")
    refused = grid_queue.judge_kept(folder, lambda _line: days, path)
    assert list(refused) == [f"{FAMILY}-LSE-NOPE.jsonl"]
