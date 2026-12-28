"""The search's count of its tries takes an older note's word (RB-994)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from test_strategy import _walk

from lab import grind, universe


def test_the_count_of_tries_opens_no_kept_rows_a_note_of_the_older_form_answers_for(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Notes written before the finds were counted hold five figures, the tries and the file's
    size among them: they answer the count. One whose file has grown since is still opened."""
    lines, walk = grind.order(universe.UNIVERSE[:4])[:3], _walk(3, 400)
    grind.walk({"ema_cross": ((5, 21), (9, 21))}, lines, lambda _: walk, tmp_path, 100)
    notes = sorted(tmp_path.glob("*.note"))
    for note in notes:
        held = json.loads(note.read_text(encoding="utf-8"))
        note.write_text(json.dumps({k: v[:5] for k, v in held.items()}), encoding="utf-8")
    opened: list[str] = []
    real = Path.open

    def watched(self: Path, *args: object, **kwargs: object) -> object:
        if self.suffix == ".jsonl":
            opened.append(self.name)
        return real(self, *args, **kwargs)  # type: ignore[call-overload]

    monkeypatch.setattr(Path, "open", watched)
    assert grind.tries(tmp_path) == 18
    assert opened == [], f"kept rows opened to count them again: {opened}"
    grown = notes[0].with_suffix(".jsonl")
    with real(grown, "a", encoding="utf-8") as out:
        out.write(json.dumps([[], [], []]) + "\n")
    assert grind.tries(tmp_path) == 21 and opened == [grown.name]
