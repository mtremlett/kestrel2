"""What he wrote after a big fall, its cause and his signature, is in both copies of the backup, so
a restored desk holds both (RB-1255)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from desk.day_parts import FALL_CAUSE, FALL_SIGNED
from desk.records_kept import back_up, verify

NOW = datetime(2027, 1, 4, 3, 0, tzinfo=UTC)
WORDS = {FALL_CAUSE: "2026-12-15 a bad week\n", FALL_SIGNED: "2027-01-04\n"}


def test_the_cause_and_the_signature_of_a_fall_are_in_both_copies_of_the_backup(
    tmp_path: Path,
) -> None:
    data = tmp_path / "data"
    root = data / "desk"
    root.mkdir(parents=True)
    (root / "records.csv").write_text("day\n2027-01-04\n", encoding="utf-8")
    plain = back_up(root, NOW.replace(hour=2), data)
    assert [verify(one) for one in plain] == [1, 1]  # with neither file there is none to miss
    for name, words in WORDS.items():
        (root / name).write_text(words, encoding="utf-8")
    copies = back_up(root, NOW, data)
    found = [
        {n: (one / n).read_text("utf-8") for n in WORDS if (one / n).is_file()} for one in copies
    ]
    assert found == [WORDS, WORDS]
    assert [verify(one) for one in copies] == [3, 3]  # each is hashed like any record
