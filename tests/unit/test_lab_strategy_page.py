"""RB-1276: one page lists every strategy in code, and none is missing."""

from __future__ import annotations

import json
from pathlib import Path

from desk import ticket_answers
from desk.command import ROOT
from desk.strategy import STRATEGIES
from lab import card_board, death_watch, judge_board, judge_results, strategy_page


def test_the_page_lists_every_strategy_once_with_its_state_last_verdict_and_why(
    tmp_path: Path,
) -> None:
    """One on a ticket, one refused, one stopped, one whose code has gone, the rest never asked."""
    ticket, refused, stopped = judge_board.rules()[:3]
    gone = "a_rule_whose_code_has_gone"
    answers = [
        {"strategy": ticket, "verdict": "paper trial", "rungs": {"luck": [True, 3.5, 3.0]}},
        {"strategy": refused, "verdict": "refused", "rungs": {"luck": [False, 1.25, 3.0]}},
        {"strategy": gone, "verdict": "refused", "rungs": {"costs": [False, None, 0.0]}},
    ]
    kept = tmp_path / judge_results.RESULTS
    kept.parent.mkdir()
    kept.write_text("".join(json.dumps(a | {"judged": "2026-12-30"}) + "\n" for a in answers))
    root = tmp_path / ROOT
    root.mkdir()
    row = {
        "strategy": ticket,
        "tier": next(iter(ticket_answers.TIERS)),
        "symbols": ["VUAG"],
        "answer": answers[0],
        "judged": "dollars",
    }
    tickets = {"day": "2026-12-31", "tickets": [row]}
    (root / ticket_answers.TICKETS_ON).write_text(json.dumps(tickets))
    stop = {stopped: {"day": "2026-12-30", "why": "paper fell too far"}}
    (root / death_watch.DEATH_STOPS).write_text(json.dumps(stop))
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}

    assert strategy_page.main({"KESTREL2_DATA": str(tmp_path)}) == 0
    page = kept.parent / "strategies.md"
    text = page.read_text(encoding="utf-8")
    lines = [one for one in text.splitlines() if one.startswith("- ")]
    said = {one[2:].split(": ")[0]: one for one in lines}
    names = {*judge_board.askable(), *card_board.names(), *STRATEGIES, gone}
    assert set(said) == names and len(lines) == len(names), "a strategy is missing or told twice"
    assert str(len(names)) in text.split("\n- ")[0], "the head does not say how many"
    assert "on a paper ticket" in said[ticket]
    assert "not on paper" in said[refused] and "luck 1.25" in said[refused]
    assert "stopped on 2026-12-30: paper fell too far" in said[stopped]
    assert "not judged yet" in said[stopped]
    assert "REFUSED" in said[gone].upper()
    for name in names - {ticket, refused, stopped, gone}:
        assert "not on paper" in said[name] and "not judged yet" in said[name], name
    assert before == {p: p.read_bytes() for p in before}, "another file was changed"
