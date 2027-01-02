"""Every wave's kept results are judged, whether or not the rule book names it (RB-1114)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

from test_lab_grid_queue import _days, _trades

from desk.store import Bar
from lab import grid_judge, grid_queue, search_waves


def _keep(folder: Path, family: str, bars: list[Bar], settings: Sequence[tuple[int, ...]]) -> None:
    """A line's kept file as the grind writes it, each setting earning in both halves."""
    rows = [[list(s), "fixed", _trades(True, True)] for s in settings]
    head = grid_judge.key_of(family, bars)
    text = f"{json.dumps(head)}\n{json.dumps(rows)}\n"
    (folder / f"{family}-LSE-VUSA.jsonl").write_text(text, encoding="utf-8")


def test_every_waves_kept_results_are_judged_and_a_find_is_listed_under_its_own_name(
    tmp_path: Path,
) -> None:
    """One file a wave, rate of change holding its whole neighbourhood, the others three
    settings of theirs: none is refused, and the rate of change find is listed with every try."""
    flat = Decimal(100)
    bars = [Bar(d, flat, flat, flat, flat, 1000) for d in _days(1500)]
    folder, path = tmp_path / "grind", tmp_path / grid_queue.WAITING_FILE
    folder.mkdir()
    for family in search_waves.WAVES:
        settings = search_waves.settings(family)
        _keep(folder, family, bars, settings if family == "roc" else settings[:3])

    assert grid_queue.judge_kept(folder, lambda _: bars, path) == {}
    found = [entry for entry in grid_queue.waiting(path) if entry.family == "roc"]
    tries = len(search_waves.settings("roc")) + 3 * (len(search_waves.WAVES) - 1)
    assert [(e.line, e.timeframe, e.stop, e.tries) for e in found] == [
        ("LSE-VUSA", "daily", "fixed", tries)
    ]
