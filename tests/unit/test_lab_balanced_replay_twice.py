"""The four-line holding's daily gains kept at twice the true costs beside the true ones, the first
book the whole-pot test reads (RB-1156)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest
from test_lab_balanced_replay import RATES, SWINGS, _bars, _door

from lab import balanced_replay


def test_the_replay_at_twice_true_costs_keeps_its_own_days_and_leaves_the_true_ones_alone(
    tmp_path: Path,
) -> None:
    """Asked for twice (`<data folder> 2`), the same days are kept in a file of their own that
    says its costs; what was kept at true costs does not change by a byte."""
    held = {symbol: _bars(swing) for symbol, swing in SWINGS.items()}
    door, judged = _door(held), tmp_path / "judge"
    #: with no days kept at true costs there is nothing to match: told, and nothing kept
    assert balanced_replay.main([str(tmp_path), "2"], door=door, rates=RATES) == 1
    assert not judged.exists()
    assert balanced_replay.main([str(tmp_path)], door=door, rates=RATES) == 0
    true = {p.name: p.read_bytes() for p in judged.iterdir()}
    assert set(true) == {"balanced_replay.json", "balanced_replay_days.json"}
    path = judged / "balanced_replay_days_twice.json"

    assert balanced_replay.main([str(tmp_path), "2"], door=door, rates=RATES) == 0
    assert path.exists(), "the replay keeps no days at twice the true costs"
    first = path.read_bytes()
    twice = json.loads(first)
    assert twice["times_true_costs"] == 2
    gains = json.loads(true["balanced_replay_days.json"])
    assert list(twice["gains"]) == list(gains), "the same days at both levels of cost"
    once = json.loads(true["balanced_replay.json"])["costs_pounds"]
    assert twice["costs_pounds"] == pytest.approx(2 * once, rel=0.02)
    ends = [math.prod(1 + g for g in each.values()) for each in (twice["gains"], gains)]
    assert ends[0] < ends[1], "dearer trades leave the pot worth less"

    held["VUAG"] = _bars(0.5)
    assert balanced_replay.main([str(tmp_path), "2"], door=door, rates=RATES) == 1
    assert path.read_bytes() == first, "a run that differs is told and not kept"
    for wrong in ("0.5", "nan"):
        with pytest.raises(ValueError, match="costs"):
            balanced_replay.main([str(tmp_path), wrong], door=door, rates=RATES)
    assert {p.name: p.read_bytes() for p in judged.iterdir()} == {**true, path.name: first}
    path.unlink()  #: the true days are now of other sessions than this run's
    (judged / "balanced_replay_days.json").write_text('{"2025-01-02": 0.0}', encoding="utf-8")
    assert balanced_replay.main([str(tmp_path), "2"], door=door, rates=RATES) == 1
    assert not path.exists()
