"""The keeper's receipt is written under readers: none holds it up, no line is lost."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, keeper, lines
from desk import keeper_receipt as receipt
from desk.store import Bar

NOW = datetime(2026, 11, 23, 9, 0, tzinfo=UTC)


def test_a_reader_holding_the_receipt_never_refuses_the_keeper(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Windows refuses a replace of an open file: the receipt only ever grows by an append."""

    def refused(*_: object) -> object:
        raise PermissionError("held open by a reader")

    receipt.write(tmp_path, NOW, ["one"], [], {"X:A 5m": "t 1"})
    folder = tmp_path / receipt.RECEIPTS
    for name in ("replace", "rename", "write_text", "write_bytes"):
        monkeypatch.setattr(Path, name, refused)
    day = folder / "2026-11-23.jsonl"
    with day.open("rb"):
        assert receipt.write(tmp_path, NOW, ["two"], [], {"X:A 5m": "t 2"}) == {"X:A 5m": "t 2"}
    assert [json.loads(ln)["done"] for ln in day.read_text("utf-8").splitlines()] == [
        ["one"],
        ["two"],
    ]
    assert sorted(p.name for p in folder.iterdir()) == [day.name]


def test_the_first_call_of_a_day_reads_what_the_day_before_saw(tmp_path: Path) -> None:
    """The newest bars are carried across midnight in the last whole line."""
    receipt.write(tmp_path, NOW, ["one"], [], {"X:A 5m": "t 1"})
    assert receipt.write(tmp_path, NOW.replace(day=24), [], [], {"X:A 5m": "t 1"}) == {}


def test_the_receipt_names_a_studied_lines_newest_bar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A studied line (AI3) is polled, not traded: its newest bar still reaches the receipt."""
    studied = next(line for line in lines.POLLED_LINES if line.symbol == "AI3")
    with bars.writing(tmp_path / keeper.HOT) as round_:
        round_.daily(
            studied, (Bar(date(2026, 11, 20), Decimal(9), Decimal(11), Decimal(8), Decimal(10), 5),)
        )
    monkeypatch.setattr(keeper, "polled", lambda *_: "polled")
    keeper.main(tmp_path, NOW, ["--polled", "5"])
    day = tmp_path / receipt.RECEIPTS / "2026-11-23.jsonl"
    assert "LSE:AI3 daily" in json.loads(day.read_text("utf-8").splitlines()[-1])["held"]
