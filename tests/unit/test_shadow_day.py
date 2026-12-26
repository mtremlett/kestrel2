"""The shadow desk lives a day on its own book and dials nothing (RB-892)."""

import socket
from datetime import date
from pathlib import Path

import pytest

from desk import running_notes, shadow_day


def test_a_shadow_day_keeps_its_own_book_and_dials_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A fixture day through the shadow desk keeps its own book, nothing dialled."""
    tried: list[object] = []

    def refuse(*args: object) -> None:
        tried.append(args)
        raise OSError("no connection may leave a shadow day")

    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)

    folder = shadow_day.live(tmp_path, date(2026, 12, 24))
    assert folder.is_relative_to(tmp_path)
    assert any(folder.rglob("*book*"))
    assert (folder / shadow_day.BOOK / "switch.csv").exists()
    kept = running_notes.notes(folder / shadow_day.BOOK)
    assert [n.what for n in kept] == ["shadow"] and "never dials" in kept[0].words
    assert tried == []
    assert [p for p in tmp_path.iterdir()] == [folder]
