"""RB-1270: the page names each rule that holds more than one paper ticket."""

from __future__ import annotations

import json
from pathlib import Path

from desk import ticket_answers
from desk.command import ROOT
from lab import judge_board, judge_results, strategy_page

RULE = "trend_50_200"
MONTHLY = "trend blend at month ends"


def _head(data: Path, names: list[str]) -> str:
    """What the page says above its first strategy, with a paper ticket for each of these."""
    (data / ROOT).mkdir(parents=True)
    (data / judge_results.RESULTS).parent.mkdir()
    answer = {"verdict": "paper trial", "rungs": {}, "judged": "2026-12-30"}
    tickets = [
        {
            "strategy": name,
            "tier": next(iter(ticket_answers.TIERS)),
            "symbols": ["VUAG"],
            "answer": answer | {"strategy": name},
            "judged": "dollars",
        }
        for name in names
    ]
    handed = {"day": "2026-12-31", "tickets": tickets}
    (data / ROOT / ticket_answers.TICKETS_ON).write_text(json.dumps(handed), encoding="utf-8")
    assert strategy_page.main({"KESTREL2_DATA": str(data)}) == 0
    page = (data / strategy_page.PAGE).read_text(encoding="utf-8")
    return page.split("\n- ")[0]


def test_a_rule_holding_more_than_one_paper_ticket_is_named_above_the_verdicts(
    tmp_path: Path,
) -> None:
    """Three settings of one trend rule, and a daily rule with its month-end form, are two rules
    counted more than once; a rule with one ticket is not named, nor is any when each has one."""
    settings = [name for name in judge_board.askable() if name.startswith(f"{RULE}[")][:2]
    other = "breakout_20_10"
    head = _head(tmp_path / "twice", [RULE, *settings, "trend blend", MONTHLY, other])
    assert (
        "One rule, more than one paper ticket, each judged as if it were the only one tried: "
        f"trend blend (2), {RULE} (3)." in head
    )
    assert other not in head
    assert "more than one paper ticket" not in _head(tmp_path / "once", [RULE, other])
