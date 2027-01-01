"""The store audit tells a fault once, and says which databases hold its line: a five-minute line
is held in both, and each of its faults was counted twice (RB-854: 965 told as 1,930)."""

from __future__ import annotations

import runpy
import sys
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, keeper_live
from desk.bars import Source
from desk.lines import POLLED_LINES
from desk.spans import Five
from desk.store import Bar

ONE, TWO = [x for x in POLLED_LINES if x.venue == "LSE" and x.leverage == 1 and not x.splits][:2]
OPEN = datetime(2026, 12, 8, 8, 0, tzinfo=UTC)
WRONG = "is a hundredfold from the bars around it a wrong unit"


def _fives(closes: list[str]) -> list[Five]:
    marks = [OPEN + timedelta(minutes=5 * n) for n in range(len(closes))]
    return [Five(at, *(Decimal(close),) * 4, 1000) for at, close in zip(marks, closes, strict=True)]


def _audited(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> str:
    monkeypatch.setattr(sys, "argv", ["audit", "--audit"])
    monkeypatch.delitem(sys.modules, "desk.audit", raising=False)
    capsys.readouterr()
    runpy.run_module("desk.audit", run_name="__main__")
    return capsys.readouterr().out


def test_a_fault_of_a_line_held_in_both_databases_is_told_once_with_the_databases_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))
    live = tmp_path / bars.LIVE
    with bars.writing(live, Source.IBKR) as round_:
        round_.five(ONE, _fives(["35", "35.1", "3510", "35.2", "3520", "35.1", "35"]))  # two wrong
        round_.five(TWO, _fives(["9", "9.1", "910", "9.2", "9.1"]))  # one wrong, its own fault
        day = Bar(date(2026, 12, 5), *(Decimal(35),) * 4, 1000)  # a Saturday: a daily fault
        round_.daily(ONE, [day])
    keeper_live.roll(live)

    said = _audited(monkeypatch, capsys)

    assert f"3 {WRONG}" in said, said  # every one of the three, and each of them once
    assert "bars audit: 3 lines, 13 bars, 5 faults" in said, said
    assert f"{ONE.symbol} on LSE (five-minute) 2" in said, said
    assert "market_history.db 2" in said, said  # the daily line's two, held in the long one alone
    assert "market_live.db and market_history.db 3" in said, said
    assert _audited(monkeypatch, capsys) == said, "the answers kept tell it the same"
