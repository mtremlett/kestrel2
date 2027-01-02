"""RB-1270: the page of strategies never tells an unproved ladder's pass as a pass."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lab import card_board, judge_counted, judge_results, strategy_page


def _page(data: Path) -> dict[str, str]:
    """Each strategy's line on the page its own command makes."""
    assert strategy_page.main({"KESTREL2_DATA": str(data)}) == 0
    text = (data / strategy_page.PAGE).read_text(encoding="utf-8")
    lines = [one[2:] for one in text.splitlines() if one.startswith("- ")]
    return {one.split(": ")[0]: one for one in lines}


def test_a_pass_from_an_unproved_ladder_is_told_as_unvalidated_on_the_page(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two answers of an earlier ladder are doubted; today's pass and a refusal stand as given."""
    old_pass, old_trial, new_pass, refused = sorted(card_board.names())[:4]
    given = [
        (old_pass, "passed", "earlier"),
        (old_trial, "paper trial", "earlier"),
        (new_pass, "passed", "today"),
        (refused, "refused", "earlier"),
    ]
    rows = [
        {
            "strategy": name,
            "verdict": verdict,
            "ladder": ladder,
            "rungs": {},
            "judged": "2027-01-01",
        }
        for name, verdict, ladder in given
    ]
    kept = tmp_path / judge_results.RESULTS
    kept.parent.mkdir(parents=True)
    kept.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    proved = judge_counted.Standing("today")
    now = [proved]
    monkeypatch.setattr(judge_counted, "standing", lambda _: now[-1])
    said = _page(tmp_path)
    for name, answered in ((old_pass, "PASSED"), (old_trial, "PAPER TRIAL")):
        doubted = f"UNVALIDATED, answered {answered} then: given by another ladder"
        assert doubted in said[name], "an earlier ladder's answer is told as it stood"
    assert "PASSED" in said[new_pass] and "UNVALIDATED" not in said[new_pass]
    assert "REFUSED" in said[refused] and "UNVALIDATED" not in said[refused]

    for broken in ({"why": "not counted"}, {"unvalidated": "an attack got through"}):
        now.append(proved._replace(**broken))
        again = _page(tmp_path)[new_pass]
        assert "UNVALIDATED" in again and next(iter(broken.values())) in again
