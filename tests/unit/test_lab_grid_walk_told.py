"""The walk's kept combinations are told back, the most widely kept first."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lab import grid_combo_search, grid_walk


def test_the_walks_results_tell_which_combinations_held_and_on_how_many_lines(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Three lines: one set kept on two of them, another on one, the third line kept none."""
    folder = tmp_path / "grid_search"
    folder.mkdir()
    wide, narrow = ["macd", "roc", "sar"], ["adx", "macd", "roc"]
    for line, kept, tried in (
        ("LSE-VUSA", [narrow, wide], 10),
        ("US-SPY", [wide], 20),
        ("US-QQQ", [], 30),
    ):
        body = {"kept": kept, "tried": tried, "total": 100}
        if line == "US-SPY":  #: the one searched since costs were charged
            body["gains"] = grid_combo_search.AFTER_COSTS
        (folder / f"combinations-{line}.json").write_text(json.dumps(body), encoding="utf-8")
    before = {path.name: path.read_bytes() for path in folder.iterdir()}

    assert grid_walk.main(["told"], {"KESTREL2_DATA": str(tmp_path)}) == 0

    head, first, second = capsys.readouterr().out.splitlines()
    assert "3 lines searched" in head and "2 kept a combination" in head
    assert "60 combinations tried" in head
    assert "2 of them judged before costs" in head and "nothing judged" in head
    assert "macd + roc + sar" in first and "2 lines: LSE-VUSA, US-SPY" in first
    assert "adx + macd + roc" in second and "1 line: LSE-VUSA" in second
    assert {path.name: path.read_bytes() for path in folder.iterdir()} == before

    for path in folder.iterdir():
        body = json.loads(path.read_text("utf-8")) | {"gains": grid_combo_search.AFTER_COSTS}
        path.write_text(json.dumps(body), encoding="utf-8")
    grid_walk.main(["told"], {"KESTREL2_DATA": str(tmp_path)})
    assert "gains are after costs" in capsys.readouterr().out.splitlines()[0]
