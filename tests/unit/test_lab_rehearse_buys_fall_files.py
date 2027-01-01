"""The cause of a big fall and his signature are in the rehearsal's copy of the desk (RB-1255)."""

from __future__ import annotations

from pathlib import Path

from desk.day_parts import FALL_CAUSE, FALL_SIGNED
from lab import rehearse_buys

WORDS = {FALL_CAUSE: "2026-12-15 a bad week\n", FALL_SIGNED: "2027-01-04\n"}


def _copied(real: Path, copy: Path) -> dict[str, str]:
    rehearse_buys.copy_files(real, copy)
    folder = copy / "desk"
    return {n: (folder / n).read_text("utf-8") for n in WORDS if (folder / n).is_file()}


def test_the_cause_and_the_signature_of_a_fall_are_in_the_rehearsals_copy(tmp_path: Path) -> None:
    real = tmp_path / "data"
    (real / "desk").mkdir(parents=True)
    assert _copied(real, tmp_path / "plain") == {}  # a desk with neither has none to miss
    for name, words in WORDS.items():
        (real / "desk" / name).write_text(words, encoding="utf-8")
    assert _copied(real, tmp_path / "copy") == WORDS
