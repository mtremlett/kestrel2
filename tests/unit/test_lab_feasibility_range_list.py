"""RB-1176: the range expected on paper belongs to the pot's frozen list, or it does not count."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from lab import feasibility, judge_pot

WANTED = "a range for the frozen list"


def _wants(data: Path) -> str:
    """What the A-GATE's fourth demand says is wanting."""
    fourth = feasibility.gate_now(data, datetime.now(UTC).date()).criteria[3]
    assert not fourth.met
    return fourth.why.partition("; wanting ")[2]


def test_a_range_is_written_and_counted_only_for_the_frozen_list(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """No list, no range; a range keeps its list's names, and counts for no other list."""
    env, asked = {"KESTREL2_DATA": str(tmp_path)}, ["range", "-2.5", "4.5"]
    kept = tmp_path / feasibility.POT_RANGE
    assert feasibility.main(env, asked) == 2, "a range was written with no list frozen"
    assert "no list is frozen" in capsys.readouterr().err
    assert not kept.exists()

    judge_pot.freeze(tmp_path, ["one", "two"], datetime.now(UTC).date())
    assert feasibility.main(env, asked) == 0, capsys.readouterr().err
    row = json.loads(kept.read_text(encoding="utf-8"))
    assert row["books"] == ["one", "two"]
    assert (row["low_percent"], row["high_percent"]) == ("-2.5", "4.5")
    assert WANTED not in _wants(tmp_path)

    listed = tmp_path / judge_pot.FROZEN_LIST
    listed.unlink()
    assert WANTED in _wants(tmp_path), "no list is frozen now"
    judge_pot.freeze(tmp_path, ["one", "three"], datetime.now(UTC).date())
    assert WANTED in _wants(tmp_path), "another list stands in its place"
