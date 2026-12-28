"""The paper door's two figures are kept with each saved answer, its refusal said in words."""

import inspect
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
    """The name is a ticked box's (RB-882); his 28 Dec (O860) ended its first half: the join takes
    no count of tries, so a find short of luck's mark is judged as a row with no search is."""
    assert list(inspect.signature(final).parameters) == ["standing", "said"]
    weak = _said(Said(True, 0.06, 0.05)) | {"market": Said(True)}  #: luck 1.0 of 3.87
    assert final(NAMES, weak).verdict is Verdict.PASSED


def test_chance_votes_for_real_money_and_never_for_paper() -> None:
    """RB-1092: a book that beats too few shuffled histories is no real money, chance named; it
    still reaches the paper trial."""
    good = _said(Said(True, 0.06, 0.05)) | {"market": Said(True), "chance": Said(True)}
    assert final(good, good).verdict is Verdict.PASSED
    got = final(good, good | {"chance": Said(False)})
    assert got.verdict is Verdict.PAPER_TRIAL and got.refused == ("chance",)
