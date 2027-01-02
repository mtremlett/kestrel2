"""RB-1159's first gate: no answer on the ten-fund mix for a rule without its own facts (O890)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pytest

from desk.lines import Line
from desk.store import Bar
from lab import judge_board as jb
from lab import (
    judge_counted,
    judge_facts,
    judge_final,
    judge_handoff,
    judge_results,
    judge_strategies,
    judge_told,
    search_door,
)

RULE, ON = "donchian_channel_breakout", date(2026, 12, 14)
WHOLE = {"market": "mix", "fill": "next open", "figures": "none printed"}
Verdict = judge_final.Verdict


class Priced(Exception):
    """The board reached the prices."""


def _door(_line: Line) -> list[Bar]:
    raise Priced


def _asks(name: str, keep: Path | None) -> str:
    """The line the board says without reading a price, or `prices`."""
    try:
        (line,) = jb.command(_door, ON, only=name, keep=keep)
    except Priced:
        return "prices"
    return line


def _kept(data: Path, name: str, verdict: Verdict) -> None:
    """The board's answer of the name, kept as the board keeps it."""
    judge_results.keep(data, name, verdict.value, {}, ON, "a" * 64)


def test_a_rule_is_judged_on_the_mix_only_when_its_facts_are_whole_and_name_the_mix(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def written(**changed: str) -> None:
        monkeypatch.setattr(judge_facts, "RULE_FACTS", {RULE: WHOLE | changed})

    monkeypatch.setattr(judge_facts, "RULE_FACTS", {})
    assert "lacks market, fill, figures" in _asks(RULE, tmp_path)
    for fact in judge_facts.FACT_KEYS:
        written(**{fact: ""})
        assert (
            _asks(RULE, tmp_path) == f"{RULE}: not judged, lacks {fact} in judge_facts.RULE_FACTS"
        )
    written(market="SPY")
    assert _asks(RULE, tmp_path).endswith("its market is SPY")
    assert _asks(RULE, None) == "prices"  #: a question that keeps nothing
    written()
    assert _asks(RULE, tmp_path) == "prices"


def test_no_house_rule_is_exempt_and_a_frozen_search_rule_is_asked_as_before(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert _asks("connors_double_7", tmp_path).endswith("its market is SPY")
    for house in judge_strategies.OTHER_FOUR:
        assert "not judged, lacks market" in _asks(house, tmp_path)
    monkeypatch.setattr(search_door, "names", lambda: (RULE,))
    assert judge_facts.held(RULE, tmp_path) is None


@pytest.mark.parametrize("before", [Verdict.PAPER_TRIAL, Verdict.PASSED])
def test_a_frozen_search_rule_asked_a_second_time_is_no_soak_test(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, before: Verdict
) -> None:
    """Its first answer kept, it is asked on, given its last-year look, and its ticket is bare; the
    same rows of a rule that is no search rule make a soak test."""
    _kept(tmp_path, RULE, before)
    assert judge_facts.soak(RULE, tmp_path)
    monkeypatch.setattr(search_door, "names", lambda: (RULE,))
    assert not judge_facts.soak(RULE, tmp_path) and _asks(RULE, tmp_path) == "prices"
    judge_facts.no_look(RULE, tmp_path)
    assert "UNPROVEN" not in judge_handoff._judged(tmp_path, RULE, ())


def test_a_rule_on_paper_without_its_facts_is_a_soak_test_asked_again_until_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """O891: asked on after an answer of an unproven ladder too, never after a refusal."""
    for said in (Verdict.PAPER_TRIAL, Verdict.PASSED, Verdict.UNPROVEN):
        _kept(tmp_path, RULE, said)
        assert judge_facts.soak(RULE, tmp_path) and _asks(RULE, tmp_path) == "prices"
    with pytest.raises(ValueError, match="UNPROVEN"):
        judge_facts.no_look(RULE, tmp_path)
    monkeypatch.setattr(judge_facts, "RULE_FACTS", {RULE: WHOLE})
    assert not judge_facts.soak(RULE, tmp_path)
    monkeypatch.undo()
    _kept(tmp_path, RULE, Verdict.REFUSED)
    assert not judge_facts.soak(RULE, tmp_path) and "not judged" in _asks(RULE, tmp_path)


def _all_pass(monkeypatch: pytest.MonkeyPatch, data: Path, *names: str) -> dict[str, str]:
    """The board's words for each name, every rung having passed it, its answers kept in `data`."""
    whole = jb.Answered(judge_final.Final(Verdict.PASSED, (), 0.5), {}, ())
    monkeypatch.setattr(jb, "answered", lambda *_: whole)
    monkeypatch.setattr(jb, "Holdings", lambda *_: None)
    monkeypatch.setattr(judge_told, "told", lambda *_: judge_told.Told(None, None, ()))
    monkeypatch.setattr(judge_results, "figures", lambda *_: {})
    monkeypatch.setattr(judge_results, "told", lambda *_: {"gain": 0.1})
    ladder = judge_counted.Standing("b" * 64)
    monkeypatch.setattr(judge_counted, "standing", lambda _: ladder)
    closes = np.zeros((1, 1), np.int64)
    return jb._told((), {name: {} for name in names}, closes, (ON,), data, ON)


@pytest.mark.parametrize("name", judge_strategies.THE_FOUR)
def test_the_boards_first_four_are_capped_from_the_first_ask_so_the_second_says_the_same(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str
) -> None:
    first = _all_pass(monkeypatch, tmp_path, name)
    kept = judge_results.newest(tmp_path)[name]
    assert kept["verdict"] == "paper trial" and kept["told"]["evidence"] == "UNPROVEN"
    assert judge_facts.SOAK_SAID in first[name]
    assert _all_pass(monkeypatch, tmp_path, name) == first
    assert judge_results.newest(tmp_path)[name] == kept
    monkeypatch.setattr(judge_facts, "RULE_FACTS", {name: WHOLE})
    assert _all_pass(monkeypatch, tmp_path, name)[name].endswith("final: passed")


def test_a_soak_tests_answer_is_never_a_pass_and_its_answer_and_ticket_say_unproven(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The board's own words and kept rows, every rung having passed: its size is not moved, and a
    rule beside it that is no soak test passes as before."""
    other = "ema_cross"
    monkeypatch.setattr(judge_facts, "RULE_FACTS", {other: WHOLE})
    for name in (RULE, other):
        _kept(tmp_path, name, Verdict.PAPER_TRIAL)
    said = _all_pass(monkeypatch, tmp_path, RULE, other)
    assert judge_facts.SOAK_SAID in said[RULE] and "UNPROVEN" not in said[other]
    assert said[RULE].endswith("final: paper trial (short of the mark: its own facts)")
    assert said[other].endswith("final: passed")
    newest = judge_results.newest(tmp_path)
    assert (newest[RULE]["verdict"], newest[RULE]["told"]["evidence"]) == (
        "paper trial",
        "UNPROVEN",
    )
    assert newest[other]["verdict"] == "passed" and "evidence" not in newest[other]["told"]
    assert judge_final.judged_size(tmp_path / judge_final.VERDICTS, RULE) == 0.5
    assert judge_handoff._judged(tmp_path, RULE, ()).endswith(judge_facts.SOAK_SAID)
    assert "UNPROVEN" not in judge_handoff._judged(tmp_path, other, ())
