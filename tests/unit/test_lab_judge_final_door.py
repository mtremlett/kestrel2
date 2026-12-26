"""The paper door's two figures are kept with each saved answer, its refusal said in words."""

import json
from datetime import UTC, datetime
from pathlib import Path

from lab.judge_final import VERDICTS, Said, Verdict, final, record

NAMES = ("costs", "luck", "market", "survival")


def _said(costs: Said) -> dict[str, Said]:
    return {
        "costs": costs,
        "luck": Said(False, 1.0, 3.87),
        "market": Said(False),
        "survival": Said(True, size=0.25),
    }


def test_a_book_that_passes_costs_and_falls_under_holding_is_saved_with_both_figures_and_why(
    tmp_path: Path,
) -> None:
    """Passed costs, under holding: refused, both Sharpes kept, the words name holding; refused
    by costs: the words name costs."""
    at = datetime(2026, 12, 25, tzinfo=UTC)
    under = _said(Said(True, 0.03, 0.05))
    got = final(NAMES, under)
    assert got.verdict is Verdict.REFUSED
    record(tmp_path, "under", got, under, at)
    paid = _said(Said(False, 0.06, 0.05))
    record(tmp_path, "paid", final(NAMES, paid), paid, at)
    rows = {
        row["strategy"]: row
        for row in map(json.loads, (tmp_path / VERDICTS).read_text("utf-8").splitlines())
    }
    door = rows["under"]["door"]
    assert (door["sharpe"], door["holding"]) == (0.03, 0.05)
    assert "holding" in door["why"] and "0.02" in door["why"]
    assert "costs" in rows["paid"]["door"]["why"]


def test_a_find_its_own_tries_explain_is_refused_and_a_row_with_no_search_is_judged_as_now() -> (
    None
):
    """RB-882: the best of a thousand settings must clear the mark for a thousand; one setting,
    or no count told, is judged as now; no mark moves down."""
    weak = {
        "costs": Said(True, 0.06, 0.05),
        "luck": Said(False, 2.5, 3.16),
        "market": Said(True),
        "survival": Said(True, size=0.25),
    }
    now = final(NAMES, weak)
    assert now.verdict is Verdict.PASSED
    assert final(NAMES, weak, searched=1) == now
    got = final(NAMES, weak, searched=1000)
    assert got.verdict is Verdict.REFUSED and "luck" in got.refused
    strong = weak | {"luck": Said(True, 4.2, 3.16)}
    assert final(NAMES, strong, searched=1000).verdict is Verdict.PASSED
