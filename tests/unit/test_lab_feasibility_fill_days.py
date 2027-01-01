"""RB-1176: the fills' cost meets the A-GATE's fourth demand only from inside its sixty sessions."""

from __future__ import annotations

import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from desk import day, streak
from lab import feasibility, judge_pot

FIRST = date(2027, 1, 12)  #: the first of the sixty sessions


def test_a_cost_verdict_counts_only_when_its_fills_reach_into_the_sixty_sessions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """All else the fourth demand asks is met; only the last day of the measured fills differs."""
    judge_pot.freeze(tmp_path, ["one"], FIRST - timedelta(5))
    monkeypatch.setattr(day, "records", lambda _root: ())
    feasibility.write_range(tmp_path, "-20", "20", FIRST - timedelta(1))
    days = [SimpleNamespace(day=FIRST + timedelta(n), profit=Decimal(0)) for n in range(-10, 60)]
    monkeypatch.setattr(day, "records", lambda _root: days)
    monkeypatch.setattr(streak, "count", lambda _records: streak.Streak(70, None, 60, 60, True))
    costs = tmp_path / feasibility.POT_COST
    costs.parent.mkdir(exist_ok=True)

    def fourth(**fills: str | None) -> feasibility.Criterion:
        costs.write_text(json.dumps({"verdict": "within", **fills}), encoding="utf-8")
        return feasibility.gate_now(tmp_path, days[-1].day).criteria[3]

    for inside in (FIRST, days[-1].day):
        told = fourth(through=inside.isoformat())
        assert told.met, told.why
    stale = FIRST - timedelta(1)
    for told in (fourth(through=stale.isoformat()), fourth(), fourth(through=None)):
        assert not told.met, f"a cost not measured inside the sixty met the demand: {told.why}"
        assert "a cost measured inside the sixty sessions" in told.why, told.why
    assert str(stale) in fourth(through=stale.isoformat()).why
