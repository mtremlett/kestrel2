"""RB-1159's first gate: no answer on the ten-fund mix for a rule without its own facts (O890)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from desk.lines import Line
from desk.store import Bar
from lab import judge_board as jb
from lab import judge_facts, search_door

RULE, ON = "donchian_channel_breakout", date(2026, 12, 14)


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


def test_a_rule_is_judged_on_the_mix_only_when_its_facts_are_whole_and_name_the_mix(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    facts = tmp_path / "facts.toml"
    monkeypatch.setattr(judge_facts, "RULE_FACTS", facts)
    whole = {"market": "mix", "fill": "next open", "figures": "none printed"}

    def written(**changed: str) -> None:
        rows = "".join(f'{k} = "{v}"\n' for k, v in (whole | changed).items() if v)
        facts.write_text(f"[{RULE}]\n{rows}", encoding="utf-8")

    facts.write_text("", encoding="utf-8")
    assert "lacks market, fill, figures" in _asks(RULE, tmp_path)
    for fact in judge_facts.FACT_KEYS:
        written(**{fact: ""})
        assert _asks(RULE, tmp_path) == f"{RULE}: not judged, lacks {fact} in facts.toml"
    written(market="SPY")
    assert _asks(RULE, tmp_path).endswith("its market is SPY")
    assert _asks(RULE, None) == "prices"  #: a question that keeps nothing
    written()
    assert _asks(RULE, tmp_path) == "prices"


def test_double_7_is_turned_away_and_what_trades_or_is_not_a_catalogue_rule_is_asked_as_before(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert _asks("connors_double_7", tmp_path).endswith("its market is SPY")
    for house in ("index pullback", "turn of the month"):
        assert _asks(house, tmp_path) == "prices"
    monkeypatch.setattr(search_door, "names", lambda: (RULE,))
    assert judge_facts.held(RULE, tmp_path) is None
    monkeypatch.undo()
    trading = {"connors_double_7": {"verdict": judge_facts.TRADING[0]}}
    monkeypatch.setattr(judge_facts.judge_results, "newest", lambda _data: trading)
    assert _asks("connors_double_7", tmp_path) == "prices"
