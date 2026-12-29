"""RB-1159: an old answer from the ten-fund mix is told as unproven, never as a verdict."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from lab import judge_final, judge_results

REFUSED = judge_final.Verdict.REFUSED.value
TRIAL = judge_final.Verdict.PAPER_TRIAL.value
KEPT = {
    "connors_double_7": REFUSED,
    "ema_cross": TRIAL,
    "g1417": REFUSED,  #: Double 7 as a card row, on SPY alone
    "trend blend": REFUSED,  #: a house strategy, made for the ten funds
}


def test_a_rules_answer_from_the_ten_fund_mix_is_told_and_counted_as_unproven(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two rules of the catalogue, a card row and a house strategy in one table."""
    for name, verdict in KEPT.items():
        rungs: dict[str, list[object]] = {"luck": [False, 1.0, 3.16]}
        judge_results.keep(tmp_path, name, verdict, rungs, date(2026, 12, 28), "a ladder")
    assert judge_results.main([], tmp_path) == 0
    lines = capsys.readouterr().out.splitlines()
    told = {name: next(x for x in lines if x.startswith(f"{name}: ")) for name in KEPT}
    for name in ("connors_double_7", "ema_cross"):
        assert told[name].startswith(f"{name}: UNPROVEN"), "a verdict from the wrong market"
        assert "ten-fund mix" in told[name] and "author's market" in told[name]
        assert KEPT[name].upper() not in told[name] and "luck 1 (" in told[name]
    for name in ("g1417", "trend blend"):
        assert told[name].startswith(f"{name}: {REFUSED.upper()}")
    (counts,) = (x for x in lines if x.startswith("RESULTS "))
    assert f"2 {REFUSED}" in counts and "2 unproven" in counts and TRIAL not in counts
    kept = judge_results.newest(tmp_path)
    assert {name: row["verdict"] for name, row in kept.items()} == KEPT
