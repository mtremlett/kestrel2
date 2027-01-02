"""The search's closing judgement ends itself after its stretch and carries on."""

from collections import Counter
from collections.abc import Callable
from pathlib import Path

import pytest

from desk.lines import Line
from lab import grid_judge, grid_queue, history_bars, universe


def test_the_closing_judgement_ends_after_its_stretch_and_the_next_call_carries_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Three kept files over two lines: one more judged a call, then one read a line."""
    first, second = universe.UNIVERSE[:2]
    folder = tmp_path / "grind"
    folder.mkdir()
    for family, line in (("ema_cross", first), ("ema_cross", second), ("rsi_mean_revert", first)):
        (folder / f"{family}-{line.venue}-{line.symbol}.jsonl").write_text("x\n", "utf-8")
    read: Counter[str] = Counter()
    judged: list[str] = []

    def reader(*_: object, **__: object) -> Callable[[Line], list[object]]:
        def bars(line: Line) -> list[object]:
            read[line.symbol] += 1
            return []

        return bars

    def judge(file: Path, *_: object) -> list[grid_queue.Entry]:
        judged.append(file.name)
        return []

    monkeypatch.setattr(history_bars, "reader", reader)
    monkeypatch.setattr(grid_judge, "key_of", lambda *_: "prices")
    monkeypatch.setattr(grid_queue, "_judge_file", judge)
    monkeypatch.setattr(grid_queue, "JUDGE_STRETCH", 0.0, raising=False)
    env = {"KESTREL2_DATA": str(tmp_path)}

    for call, left in enumerate((2, 1, 0), start=1):
        assert grid_queue.main((), env) == 0
        said = capsys.readouterr().out
        assert len(judged) == call
        if left:
            assert f"{left} kept files left to judge" in said
    assert len(set(judged)) == 3

    monkeypatch.setattr(grid_queue, "JUDGE_STRETCH", 3600.0)
    read.clear()
    assert grid_queue.main((), env) == 0
    assert read == {first.symbol: 1, second.symbol: 1}
    assert len(judged) == 3

    # a file refused every time, first in order, does not hold back a changed one
    monkeypatch.setattr(grid_queue, "JUDGE_STRETCH", 0.0)
    (folder / "ema_cross-US-0.jsonl").write_text("x\n", "utf-8")
    (folder / judged[0]).write_text("changed\n", "utf-8")
    assert 1 in [grid_queue.main((), env) for _ in range(2)]
    assert len(judged) == 4
