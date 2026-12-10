"""running_notes: the record of what the desk did is added to, never rewritten."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from desk import book, running_notes
from desk.running_notes import NOTES, Note, _note, notes

START = datetime(2026, 12, 9, 8, 0, tzinfo=UTC)


def test_a_note_is_appended_and_the_record_before_it_is_never_rewritten(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Keeping one more note leaves the earlier bytes as they were and never swaps the file."""
    for i in range(500):
        _note(tmp_path, START + timedelta(minutes=i), "gap", f"word {i}")
    before = (tmp_path / NOTES).read_bytes()

    def refuse(*_: object) -> None:
        raise AssertionError("the whole record was rewritten")

    monkeypatch.setattr(book, "_write", refuse)
    monkeypatch.setattr(book, "keep", refuse)
    last = START + timedelta(minutes=500)
    _note(tmp_path, last, "gap", "word 500")
    assert (tmp_path / NOTES).read_bytes().startswith(before)
    kept = notes(tmp_path)
    assert len(kept) == 501 and kept[-1] == Note(last, "gap", "word 500")
    assert [n.words for n in kept] == [f"word {i}" for i in range(501)]
    _note(tmp_path, last, "unclean", "once")
    _note(tmp_path, last, "unclean", "twice")
    assert len(notes(tmp_path)) == 502
    assert running_notes.HEAD == ("at", "what", "words")


def test_a_note_row_cut_short_is_named_by_its_file_and_row(tmp_path: Path) -> None:
    """A short last row, left by a step killed mid-write, is named, never a bare unpack error."""
    _note(tmp_path, START, "gap", "one")
    assert [n.words for n in notes(tmp_path)] == ["one"]
    with (tmp_path / NOTES).open("a", encoding="utf-8", newline="") as out:
        out.write(f"{START.isoformat()},gap\r\n")
    with pytest.raises(ValueError, match=r"running\.csv.*row 3"):
        notes(tmp_path)
