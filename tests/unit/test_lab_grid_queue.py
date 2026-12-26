"""Each find goes once to the ladder's waiting list, whole (RB-828)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from lab import grid_queue
from lab.grid_finds import Found, Kind

WHERE = {"family": "ema_cross", "line": "SPY", "timeframe": "daily", "stop": "trail"}


def test_a_find_is_written_once_with_all_its_parts_and_a_lead_or_refusal_is_refused(
    tmp_path: Path,
) -> None:
    """Two finds, one put twice, read back as two whole entries; a lead and a refusal refused."""
    path = tmp_path / "waiting.jsonl"
    assert grid_queue.waiting(path) == ()
    first = Found(Kind.FIND, (5, 25), "(5, 25) 2 deep and earns on later years")
    second = Found(Kind.FIND, (20, Decimal("0.5")), "(20, 0.5) 2 deep and earns on later years")
    grid_queue.add(path, first, tries=77224, **WHERE)
    other = {"family": "kell_breakout", "line": "VUSA", "timeframe": "1h", "stop": "atr"}
    grid_queue.add(path, second, tries=27, **other)
    grid_queue.add(path, first, tries=77224, **WHERE)
    kept = path.read_bytes()
    for bad in (Found(Kind.LEAD, (5, 25), "a lead"), Found(Kind.REFUSED, None, "no plateau")):
        with pytest.raises(ValueError, match=bad.kind.value):
            grid_queue.add(path, bad, tries=9, **WHERE)
    assert path.read_bytes() == kept
    assert grid_queue.waiting(path) == (
        grid_queue.Entry("ema_cross", (5, 25), "SPY", "daily", "trail", 77224),
        grid_queue.Entry("kell_breakout", (20, Decimal("0.5")), "VUSA", "1h", "atr", 27),
    )


def test_each_find_joins_the_ladders_list_once_with_its_rule_line_bars_stop_and_tries(
    tmp_path: Path,
) -> None:
    """A find with no tries is refused and leaves no file; one with tries is kept whole."""
    path = tmp_path / "waiting.jsonl"
    find = Found(Kind.FIND, (30, 30), "(30, 30) 2 deep and earns on later years")
    with pytest.raises(ValueError, match="tries"):
        grid_queue.add(path, find, tries=0, **WHERE)
    assert not path.exists()
    grid_queue.add(path, find, tries=1, **WHERE)
    assert grid_queue.waiting(path) == (
        grid_queue.Entry("ema_cross", (30, 30), "SPY", "daily", "trail", 1),
    )
