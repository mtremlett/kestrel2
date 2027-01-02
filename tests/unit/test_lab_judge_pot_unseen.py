"""RB-1270: the pot's verdict says how many of its judged days came after its list was frozen."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest
from test_lab_balanced_replay import _bars, _door

from desk import venues
from desk.orders import BALANCED_WORD
from lab import judge_pot, pot_books
from lab.balanced_replay import DAYS_FILE, REPLAY_FILE

DAYS = venues.sessions("LSE", date(2024, 1, 2), date(2025, 10, 31))
GAINS = len(DAYS) - 1  #: a gain a day after the first, its later half judged
JUDGED = GAINS - GAINS // 2


def _judged(home: Path, frozen: date) -> dict[str, object]:
    """The pot's kept verdict, its list frozen on this day, by the two commands as they run."""
    draws = np.random.default_rng(3).normal(0.0005, 0.005, GAINS)
    gains = {str(day): float(gain) for day, gain in zip(DAYS[1:], draws, strict=True)}
    kept = ((REPLAY_FILE, {"first": str(DAYS[0])}), (DAYS_FILE, gains))
    for file, said in kept:
        (home / file).parent.mkdir(parents=True, exist_ok=True)
        (home / file).write_text(json.dumps(said), encoding="utf-8")
    judge_pot.freeze(home, [BALANCED_WORD], frozen)
    door = _door({"VUAG": _bars(0.01), "ERNS": _bars(0.0001)})
    assert pot_books.main([str(home), "1"], door=door) == 0
    assert judge_pot.main(home / pot_books.POT_FILES[1], home) in (0, 1)
    row: dict[str, object] = json.loads((home / judge_pot.POT_VERDICTS).read_text("utf-8"))
    return row


def test_the_pots_verdict_says_how_many_judged_days_came_after_its_list_was_frozen(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Frozen with forty judged days still to come, forty are unseen; frozen after them all, none
    is, and the verdict says it has no unseen evidence. The answer itself is the same in both."""
    some = _judged(tmp_path / "some", DAYS[-41])
    said = capsys.readouterr().out
    assert f"40 of the {JUDGED} judged days came after the list was frozen on {DAYS[-41]}" in said
    assert "no unseen evidence" not in said
    none = _judged(tmp_path / "none", DAYS[-1] + timedelta(1))
    said = capsys.readouterr().out
    assert f"0 of the {JUDGED} judged days came after the list was frozen" in said
    assert "no unseen evidence" in said
    assert (some.pop("unseen_days"), none.pop("unseen_days")) == (40, 0)
    assert some == none, "the count is told and changes no answer"
