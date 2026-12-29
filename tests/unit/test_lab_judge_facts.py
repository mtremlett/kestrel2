"""RB-1159: no published rule is judged on the ten-fund mix without its own facts."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from pathlib import Path

import pytest

from desk.lines import Line
from desk.store import Bar
from lab import judge_board, judge_final, judge_results, search_door

RAN = date(2026, 12, 29)
RULE, ON_PAPER = "ema_cross", "donchian_channel_breakout"
READ = "prices read"
MIX = [fund.symbol for fund in judge_board.funds()[:-1]]  #: the nine risky funds, cash held aside
WHOLE: dict[str, str | tuple[str, ...]] = {
    "market": tuple(MIX),
    "fill": "next_open",
    "figures": "none printed",
}


class PricesRead(Exception):
    """The board went as far as asking for a price."""


def _door(line: Line) -> Sequence[Bar]:
    raise PricesRead(line.symbol)


def _said(only: str | None, keep: Path | None) -> str:
    """The board's own command: its one line, or that it went on to the prices."""
    try:
        return "\n".join(judge_board.command(_door, RAN, only=only, keep=keep))
    except PricesRead:
        return READ


def test_a_rule_is_judged_on_the_mix_only_when_its_facts_are_whole_and_name_the_mix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No facts, each fact left out in turn, another market, then the mix itself."""
    bare = _said(RULE, tmp_path)
    assert bare.startswith(f"{RULE}: not judged"), "a rule with no facts went on to the prices"
    assert all(fact in bare for fact in WHOLE), "each fact it lacks is named"
    double = _said("connors_double_7", tmp_path)
    assert double.startswith("connors_double_7: not judged") and "SPY" in double
    assert judge_results.newest(tmp_path) == {}, "not judged is no answer: nothing is kept"

    from lab import judge_facts

    def write(facts: dict[str, str | tuple[str, ...]]) -> None:
        monkeypatch.setitem(judge_facts.RULE_FACTS, RULE, facts)

    for left_out in WHOLE:
        write({fact: said for fact, said in WHOLE.items() if fact != left_out})
        said = _said(RULE, tmp_path)
        assert said.startswith(f"{RULE}: not judged") and left_out in said
        assert not any(fact in said for fact in WHOLE if fact not in (left_out, "market"))
    write(WHOLE | {"market": ("QQQ",)})
    said = _said(RULE, tmp_path)
    assert said.startswith(f"{RULE}: not judged") and "QQQ" in said
    write(WHOLE)
    assert _said(RULE, tmp_path) == READ, "whole facts that name the mix are judged on it"

    trial = judge_final.Verdict.PAPER_TRIAL.value
    judge_results.keep(tmp_path, ON_PAPER, trial, {}, RAN, "a ladder")
    monkeypatch.delitem(judge_facts.RULE_FACTS, RULE)
    for name in (ON_PAPER, None, "trend blend", search_door.names()[0]):
        assert _said(name, tmp_path) == READ, f"{name} is asked as before"
    assert _said(RULE, None) == READ, "a question that keeps no answer is asked as before"
