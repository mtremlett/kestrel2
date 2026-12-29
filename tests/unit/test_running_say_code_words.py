"""The day's code is told to him in words that stand when the door has taken the code out."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock

from desk import messenger, running_say
from desk.running_notes import _note, notes

HEADS = ("f89c33f3461b2f6d2f1c0a9be7d5c4a3b2c1d0e9", "ff74856d5a1b2c3d4e5f60718293a4b5c6d7e8f9")


def test_the_days_code_is_told_once_in_words_that_stand_without_the_code(tmp_path: Path) -> None:
    """28 December: two pre-flights kept two codes and his phone read "is on main" twice. The
    record keeps both; he is told once that day, in a sentence of its own."""
    morning = datetime(2026, 12, 28, 8, 2, tzinfo=UTC)
    for minute, head in zip((15, 45), HEADS, strict=True):
        _note(tmp_path, morning.replace(hour=7, minute=minute), running_say.COMMIT_NOTE, head)
    running_say._owed(tmp_path, morning, {}, Mock(), notes(tmp_path))
    kept = [n.words for n in notes(tmp_path) if n.what == running_say.COMMIT_NOTE]
    assert kept == list(HEADS)
    told = [messenger.plain(asked.text) for asked in messenger.waiting(tmp_path)]
    assert len(told) == 1, f"his phone is told {len(told)} times: {told}"
    assert told[0][:1].isupper() and "code" in told[0] and len(told[0].split()) >= 4, told
