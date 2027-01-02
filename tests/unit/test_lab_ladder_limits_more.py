"""RB-1270, clause five: the limits the two audits found beside the first seven are named too."""

from __future__ import annotations

import json
from pathlib import Path

from desk.command import ROOT
from lab import judge_results, ladder_limits, strategy_page

FIGURES = {
    "own market": ("10 funds",),
    "setting picked": ("3 times",),
    "marks moved": ("2.97", "3.97", "3.0"),
    "paper days": ("60 days", "0.5"),
    "one cost table": ("1 London",),
    "worst years": ("0 rows",),
    "search tries": ("0 of",),
}


def test_the_seven_limits_the_audits_found_beside_the_first_stand_above_the_verdicts(
    tmp_path: Path,
) -> None:
    """The page's own command prints each one, its figure and its day, before any strategy."""
    (tmp_path / ROOT).mkdir()
    kept = tmp_path / judge_results.RESULTS
    kept.parent.mkdir()
    row = {"verdict": "refused", "rungs": {"luck": [False, 1.25, 3.0]}, "judged": "2026-12-30"}
    kept.write_text(json.dumps(row | {"strategy": "gone_rule"}) + "\n", encoding="utf-8")

    assert strategy_page.main({"KESTREL2_DATA": str(tmp_path)}) == 0
    text = (kept.parent / "strategies.md").read_text(encoding="utf-8")
    head = text.split("\n- ")[0]
    missing = sorted(set(FIGURES) - set(ladder_limits.LIMITS))
    assert not missing, f"limits the page does not name: {missing}"
    for name, figures in FIGURES.items():
        sentence = ladder_limits.LIMITS[name]
        assert sentence in head, f"{name} is not above the first strategy"
        assert "1 January 2027" in sentence, f"{name} names no day"
        for figure in figures:
            assert figure in sentence, f"{name} does not say {figure}"
