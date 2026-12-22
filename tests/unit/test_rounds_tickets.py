"""A round hands the day the judged strategies' tickets, and a bad file sends nothing."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_running import MON, _desk

from desk import day, restop, rounds, running_notes, tickets


def test_a_round_hands_the_day_the_tickets_and_a_file_it_refuses_is_told_and_hands_none(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seen: list[object] = []

    def trade(*_: object, handed: object = None, **__: object) -> tuple[()]:
        seen.append(handed)
        return ()

    monkeypatch.setattr(day, "trade", trade)
    monkeypatch.setattr(restop, "move", lambda *_: {})
    desk = _desk(tmp_path)[0]
    path = desk.root / tickets.TICKETS_ON
    rounds._round(desk, None, "LSE", MON)  # type: ignore[arg-type]
    path.write_text('{"day": "2026-11-13", "tickets": []}', encoding="utf-8")
    rounds._round(desk, None, "LSE", MON)  # type: ignore[arg-type]
    given = tickets.handed(desk.root)
    path.write_text("{", encoding="utf-8")
    rounds._round(desk, None, "LSE", MON)  # type: ignore[arg-type]
    assert seen == [tickets.NONE_HANDED, given, None]
    assert given.day is not None
    told = {note.what for note in running_notes.notes(desk.root)}
    assert f"{tickets.TICKETS_ON} refused" in told
