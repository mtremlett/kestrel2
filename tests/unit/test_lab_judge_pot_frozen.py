"""RB-1156: the pot's list is frozen before any judging, judged once, and its verdict kept."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import numpy as np
import pytest
from test_lab_judge_pot import DAYS, EARLY, EDGE, _books

from lab import judge_pot

FROZEN = date(2026, 12, 30)


def _file(folder: Path, names: list[str]) -> Path:
    market = np.random.default_rng(3).normal(0.0002, 0.01, DAYS)
    days = [book.returns.tolist() for book in _books(EDGE, 1.0, 9)]
    said = {
        "insample": EARLY,
        "market": market.tolist(),
        "cash": [0.0] * DAYS,
        "times_true_costs": 2,
    }
    file = folder / f"{names[0]}.json"
    books = dict(zip(names, days, strict=True))
    file.write_text(json.dumps(said | {"books": books}), encoding="utf-8")
    return file


def test_a_pot_is_judged_once_and_only_on_the_list_frozen_before_it(tmp_path: Path) -> None:
    names, others = [f"strong-{n}" for n in range(6)], [f"other-{n}" for n in range(6)]
    data = tmp_path / "data"
    kept = data / "judge" / "pot_verdicts.jsonl"
    judge_pot.freeze(tmp_path / "unused", names, FROZEN)
    with pytest.raises(ValueError, match="no list is frozen"):
        judge_pot.main(_file(tmp_path, names), data)
    with pytest.raises(ValueError, match="each once"):
        judge_pot.freeze(data, [], FROZEN)
    judge_pot.freeze(data, names[::-1], FROZEN)
    judge_pot.freeze(data, names, date(2027, 1, 4))
    listed = json.loads((data / "judge" / "pot_list.json").read_text(encoding="utf-8"))
    assert listed == {"frozen": str(FROZEN), "books": names}, "the first freeze stands"
    with pytest.raises(ValueError, match=str(FROZEN)):
        judge_pot.freeze(data, others, date(2027, 1, 4))
    with pytest.raises(ValueError, match="frozen"):
        judge_pot.main(_file(tmp_path, others), data)
    assert not kept.exists(), "a refused judging keeps nothing"
    assert judge_pot.main(_file(tmp_path, names), data) == 0
    with pytest.raises(ValueError, match="judged once"):
        judge_pot.main(_file(tmp_path, names), data)
    (row,) = [json.loads(x) for x in kept.read_text(encoding="utf-8").splitlines()]
    assert row["books"] == names and row["passed"] is True and row["times_true_costs"] == 2
    assert {"day", "luck", "over_market", "inside"} <= set(row)
