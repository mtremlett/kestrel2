"""RB-1270, clause five: every limit of the ladder still standing is named beside its verdicts."""

from __future__ import annotations

import json
from pathlib import Path

from desk.command import ROOT
from lab import judge_results, ladder_limits, strategy_page

NAMED = {
    "survivors only",
    "easier planted markets",
    "short histories",
    "years already searched",
    "no crash history",
    "account size",
    "paper by luck",
}


def test_every_limit_and_the_passes_luck_would_give_stand_above_the_verdicts(
    tmp_path: Path,
) -> None:
    """One try in 741 clears a mark of three by luck, so of 741 judged about one would."""
    (tmp_path / ROOT).mkdir()
    kept = tmp_path / judge_results.RESULTS
    kept.parent.mkdir()
    row = {"verdict": "refused", "rungs": {"luck": [False, 1.25, 3.0]}, "judged": "2026-12-30"}
    rows = [json.dumps(row | {"strategy": f"gone_rule_{n}"}) for n in range(741)]
    kept.write_text("\n".join(rows) + "\n", encoding="utf-8")

    assert strategy_page.main({"KESTREL2_DATA": str(tmp_path)}) == 0
    text = (kept.parent / "strategies.md").read_text(encoding="utf-8")
    head = text.split("\n- ")[0]
    assert set(ladder_limits.LIMITS) >= NAMED
    for name, sentence in ladder_limits.LIMITS.items():
        assert sentence in head, f"{name} is not above the first strategy"
    assert "about 1.0 of the 741 judged would pass by luck alone" in head
