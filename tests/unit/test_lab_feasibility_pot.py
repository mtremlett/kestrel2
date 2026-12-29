"""RB-1175: the A-GATE's third demand reads the kept verdict on the frozen list."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from lab import feasibility

TODAY = date(2027, 1, 20)
BOOKS = ["four lines", "one strategy"]
PASSED: dict[str, Any] = {
    "day": "2027-01-15",
    "books": BOOKS,
    "times_true_costs": 2,
    "luck": 3.4,
    "over_market": 0.02,
    "inside": 0.97,
    "passed": True,
}


def _asked(data: Path, *rows: dict[str, Any]) -> feasibility.Criterion:
    home = data / "judge"
    home.mkdir(parents=True, exist_ok=True)
    listed = {"frozen": "2027-01-14", "books": BOOKS}
    (home / "pot_list.json").write_text(json.dumps(listed), encoding="utf-8")
    text = "".join(json.dumps(row) + "\n" for row in rows)
    (home / "pot_verdicts.jsonl").write_text(text, encoding="utf-8")
    return feasibility.gate_now(data, TODAY).criteria[2]


def test_the_third_demand_is_met_only_by_a_passed_verdict_on_the_frozen_list(
    tmp_path: Path,
) -> None:
    good = _asked(tmp_path / "good", PASSED)
    assert good.met, f"a passed verdict on the frozen list is on record: {good.why}"
    none = feasibility.gate_now(tmp_path / "none", TODAY).criteria[2]
    assert not none.met and "no list is frozen" in none.why
    unjudged = _asked(tmp_path / "unjudged")
    assert not unjudged.met and "no verdict" in unjudged.why
    failed = _asked(tmp_path / "failed", PASSED, PASSED | {"passed": False, "luck": 1.25})
    assert not failed.met and all(x in failed.why for x in ("1.25", "0.02", "0.97"))
    cheap = _asked(tmp_path / "cheap", PASSED | {"times_true_costs": 1})
    assert not cheap.met and "cost" in cheap.why
    other = _asked(tmp_path / "other", PASSED | {"books": ["four lines", "another"]})
    assert not other.met and "another list" in other.why
    early = _asked(tmp_path / "early", PASSED | {"day": "2027-01-13"})
    assert not early.met and "2027-01-13" in early.why
    with pytest.raises(ValueError, match=r"pot_verdicts\.jsonl"):
        _asked(tmp_path / "broken", PASSED | {"passed": "no"})
    cheaper = PASSED | {"day": "2027-01-16", "times_true_costs": 1}
    assert _asked(tmp_path / "after", PASSED, cheaper).met, "cheap judging undid the dear"
    again = PASSED | {"day": "2027-01-16", "times_true_costs": 3}
    assert not _asked(tmp_path / "retried", PASSED | {"passed": False}, again).met
    with pytest.raises(ValueError, match="times_true_costs"):
        _asked(tmp_path / "nan", PASSED | {"times_true_costs": float("nan")})
