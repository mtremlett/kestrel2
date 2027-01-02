"""The walk searches combinations on every time frame and tells each apart."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from desk import bars
from lab import grid_combo_search, grid_mtf_search, grid_orb_search, grind, universe


def test_the_walk_searches_every_time_frame_and_tells_each_apart(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from lab import grid_walk

    first, second = [line.symbol for line in grind.order(universe.UNIVERSE)][:2]
    asked: list[tuple[str, ...]] = []

    def combinations(argv: Sequence[str], _env: Mapping[str, str]) -> int:
        asked.append(tuple(argv))
        if tuple(argv) == (first, "10m"):
            raise ValueError("the store holds no 10m bar")
        return 0

    monkeypatch.setattr(grid_mtf_search, "main", lambda _argv, _env: 0)
    monkeypatch.setattr(grid_orb_search, "main", lambda _argv, _env: 0)
    monkeypatch.setattr(grid_combo_search, "main", combinations)
    folder = tmp_path / "grid_search"
    folder.mkdir()
    (folder / "walk-done.json").write_text(json.dumps([first]), encoding="utf-8")
    env = {"KESTREL2_DATA": str(tmp_path)}
    assert grid_walk.main(["2"], env) == 0
    frames = [frame for frame in grind.FRAMES if frame != bars.DAILY]
    expected = [(first, f) for f in frames] + [(second,)] + [(second, f) for f in frames]
    assert asked == expected, "every time frame, and a line's days once"
    assert f"{first} 10m: the store holds no 10m bar" in capsys.readouterr().out
    assert grid_walk.main(["1"], env) == 0
    assert (first, "4h") not in asked[len(expected) :], "time frames are searched once"

    body = {"kept": [["adx", "macd", "roc"]], "tried": 5, "total": 5}
    for frame in ("4h", "five-minute"):
        name = f"combinations-LSE-VUSA-{frame}.json"
        (folder / name).write_text(json.dumps(body), encoding="utf-8")
    capsys.readouterr()
    assert grid_walk.main(["told"], env) == 0
    said = capsys.readouterr().out.splitlines()
    assert said[0].startswith("0 lines searched"), said
    for frame in ("4h", "five-minute"):
        assert f"{frame}: adx + macd + roc: 1 line: LSE-VUSA" in said, said
        assert any(row.startswith(f"{frame}: 1 lines searched") for row in said), said
