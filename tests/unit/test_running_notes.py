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


def test_a_note_that_names_its_day_and_says_the_same_again_is_kept_once_that_day(
    tmp_path: Path,
) -> None:
    """On 21 December his phone had last week's blocked signals three times, once a round. A note
    named for a day is that day's: the same words again are not kept, so not told again."""
    morning = datetime(2026, 12, 21, 9, 1, tzinfo=UTC)
    noon, evening = morning + timedelta(hours=5), morning + timedelta(hours=6)
    for at in (morning, noon, evening):
        _note(tmp_path, at, "blocked 2026-12-21", "BLOCKED last week: GATE 21.")
        _note(tmp_path, at, "stranger", "VUSA: 1 shares the desk did not buy")
    _note(tmp_path, evening, "interest 2026-12-21", "INTEREST: £1.00")
    _note(tmp_path, evening, "interest 2026-12-21", "INTEREST: £1.10")
    kept = [(n.at, n.what, n.words) for n in notes(tmp_path)]
    assert [at for at, what, _ in kept if what.startswith("blocked")] == [morning]
    assert len([1 for _, what, _ in kept if what == "stranger"]) == 3, "no day in its name"
    assert [w for _, what, w in kept if what.startswith("interest")] == [
        "INTEREST: £1.00",
        "INTEREST: £1.10",
    ], "new words are new"
