"""A round whose venue's index line is left out says its market filter read none (R-MONEY-83)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_running import MON, _desk

from desk import day, restop, rounds, running_notes, trend
from desk.lines import LINES


def test_a_round_whose_index_line_is_left_out_says_its_market_filter_read_none(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """ISF with no bar of the session before is left out: the note names it as the index the
    market filter read none of; with ISF fresh nothing of the kind is said."""
    monkeypatch.setattr(day, "trade", lambda *_, **__: ())
    monkeypatch.setattr(restop, "move", lambda *_: {})
    index = next(line for line in LINES if line.symbol == trend.INDEX["LSE"])
    desk = _desk(tmp_path)[0]
    given, parked = desk.held(MON.date())
    fresh = next(iter(given.values()))  #: VUAG's bars, of the session before
    words: list[str] = []
    for series in ((), fresh):
        held = ({**given, index: series}, parked)
        one = replace(desk, held=Mock(return_value=held))
        rounds._round(one, None, "LSE", MON)  # type: ignore[arg-type]
        said = [n.words for n in running_notes.notes(one.root) if n.what == "orders LSE"]
        words.append(said[-1])
    assert "market filter read no index this round: ISF" in words[0]
    assert "market filter" not in words[1]
