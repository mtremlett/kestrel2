"""The judging of the grind's kept rows, in its one home (RB-1114)."""

from __future__ import annotations

import importlib
import json
from decimal import Decimal
from pathlib import Path

from test_lab_grid_queue import FAMILY, _days, _plant

from desk.store import Bar
from lab import grid_queue


def test_one_setting_of_equal_gains_is_left_out_and_the_rest_of_its_file_is_judged(
    tmp_path: Path,
) -> None:
    """The last planted setting gains 2 per cent on every trade: the find beside it is listed. A
    file with no setting left to judge is refused by name, never passed as holding no find."""
    flat = Decimal(100)
    bars = [Bar(d, flat, flat, flat, flat, 1000) for d in _days(1500)]
    folder, path = tmp_path / "grind", tmp_path / grid_queue.WAITING_FILE
    _plant(folder, bars)
    (file,) = folder.glob("*.jsonl")
    lines = file.read_text(encoding="utf-8").splitlines()
    rows = json.loads(lines[-1])
    for row in rows:
        row[2] = [[b, b + 6, "100", "102"] for b in (*range(5, 805, 20), *range(1005, 1485, 12))]
    lines[-1] = json.dumps(rows)
    file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    assert grid_queue.judge_kept(folder, lambda _: bars, path) == {}
    assert grid_queue.waiting(path) == (
        grid_queue.Entry(FAMILY, (21,), "LSE-VUSA", "daily", "fixed", 15),
    )
    assert callable(importlib.import_module("lab.grid_judge").halves)

    file.write_text("\n".join((lines[0], lines[-1])) + "\n", encoding="utf-8")
    refused = grid_queue.judge_kept(folder, lambda _: bars, path)
    assert "no setting that can be judged" in refused[file.name]
