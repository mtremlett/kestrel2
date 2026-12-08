"""A round hands the day the rules the INCUBATE file names (Phase 5 small-size paper)."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_running import MON, _desk

from desk import day, incubation, restop, rounds, running_notes


def test_a_round_hands_the_day_the_rules_the_incubate_file_names_and_none_without_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """No file: the switch off, none; a file: its rules; a file it refuses: told, and none."""
    seen: list[object] = []

    def trade(*_: object, incubating: object = None, **__: object) -> tuple[()]:
        seen.append(incubating)
        return ()

    monkeypatch.setattr(day, "trade", trade)
    monkeypatch.setattr(restop, "move", lambda *_: {})
    desk = _desk(tmp_path)[0]
    rounds._round(desk, None, "LSE", MON)  # type: ignore[arg-type]
    (desk.root / incubation.INCUBATE_ON).write_text("rsi2_pullback VUAG\n", encoding="utf-8")
    rounds._round(desk, None, "LSE", MON)  # type: ignore[arg-type]
    handed = incubation.handed(desk.root)
    (desk.root / incubation.INCUBATE_ON).write_text("no_such_rule VUAG\n", encoding="utf-8")
    rounds._round(desk, None, "LSE", MON)  # type: ignore[arg-type]
    assert handed != () and seen == [(), handed, ()]
    assert "INCUBATE refused" in {note.what for note in running_notes.notes(desk.root)}
