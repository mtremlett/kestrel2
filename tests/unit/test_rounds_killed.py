"""A round hands the day the strategies the KILLED file names (R-RUNGS-7, STR-17, LAD-11)."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_running import MON, _desk

from desk import day, restop, rounds, running_notes


def test_a_round_hands_the_day_the_strategies_the_killed_file_names(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """No file: none killed; a file: its names, one a line; a file it refuses, or a name no rule
    of the desk's bears: told."""
    seen: list[object] = []

    def trade(*_: object, killed: object = None, **__: object) -> tuple[()]:
        seen.append(killed)
        return ()

    monkeypatch.setattr(day, "trade", trade)
    monkeypatch.setattr(restop, "move", lambda *_: {})
    desk = _desk(tmp_path)[0]
    path = desk.root / rounds.KILLED_ON
    rows = (None, "﻿rsi2_pullback\n\n williams_r \n", "two words\n", b"\xff\xfe", "rsi2-pullback\n")
    for text in rows:
        if isinstance(text, bytes):
            path.write_bytes(text)
        elif text is not None:
            path.write_text(text, encoding="utf-8")
        rounds._round(desk, None, "LSE", MON)  # type: ignore[arg-type]
    named, misnamed = frozenset({"rsi2_pullback", "williams_r"}), frozenset({"rsi2-pullback"})
    assert seen == [frozenset(), named, frozenset(), frozenset(), misnamed]
    told = [
        n.words for n in running_notes.notes(desk.root) if n.what == f"{rounds.KILLED_ON} refused"
    ]
    assert len(told) == 3 and "'two words'" in told[0] and "rsi2-pullback: no rule" in told[2]
