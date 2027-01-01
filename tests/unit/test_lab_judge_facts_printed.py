"""Part of RB-1159: a rule whose author's figure is on file has its own facts written down too."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from desk.lines import Line
from desk.store import Bar
from lab import judge_board, judge_facts, reproduce

HILL = ("11", "8.48", "20", "75")  #: Arthur Hill, June 2016: signals, a year, fall, time in
FILLS = {reproduce.Fill.CLOSE: "at the close", reproduce.Fill.NEXT_CLOSE: "at the next day's close"}


def _door(_line: Line) -> list[Bar]:
    pytest.fail("the board read a price for a rule its author never wrote for the mix")


def test_every_rule_with_its_authors_figure_on_file_names_its_own_market(tmp_path: Path) -> None:
    """The board's own command, asked to judge and keep each, says the market it was written for."""
    printed = {f.strategy: tuple(str(s.value) for s in f.stated) for f in reproduce.FIGURES}
    fills = {f.strategy: FILLS[f.fill] for f in reproduce.FIGURES}
    printed["trend_50_200"] = HILL
    assert {"connors_double_7", "faber_tactical", "connors_rsi2"} <= set(printed)
    for name, numbers in printed.items():
        (said,) = judge_board.command(_door, date(2026, 12, 29), only=name, keep=tmp_path)
        assert "lacks" not in said, said
        facts = judge_facts.RULE_FACTS[name]
        assert said.endswith(f"not judged on the ten-fund mix, its market is {facts['market']}")
        assert facts["fill"] == fills[name], name
        assert not [n for n in numbers if n not in facts["figures"]], (name, facts["figures"])
        assert not list(tmp_path.rglob("*.jsonl")), f"{name}: an answer was kept"
