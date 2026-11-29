"""The keeper's receipt is written under readers: none holds it up, no line is lost."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from desk import keeper_receipt as receipt

NOW = datetime(2026, 11, 23, 9, 0, tzinfo=UTC)


def test_a_reader_holding_the_receipt_never_refuses_the_keeper(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Windows refuses a replace of an open file: the receipt is never replaced, and a torn
    record says the arrivals again."""

    def refused(self: Path, *_: object) -> Path:
        raise PermissionError(f"{self} is held open by a reader")

    receipt.write(tmp_path, NOW, ["one"], [], {"X:A 5m": "t 1"})
    folder = tmp_path / receipt.RECEIPTS
    monkeypatch.setattr(Path, "replace", refused)
    with (folder / "2026-11-23.jsonl").open("rb"), (folder / receipt.SEEN).open("rb"):
        assert receipt.write(tmp_path, NOW, ["two"], [], {"X:A 5m": "t 2"}) == {"X:A 5m": "t 2"}
    lines = (folder / "2026-11-23.jsonl").read_text("utf-8").splitlines()
    assert [json.loads(ln)["done"] for ln in lines] == [["one"], ["two"]]
    (folder / receipt.SEEN).write_text('{"X:A', encoding="utf-8")  # killed mid-write
    assert receipt.write(tmp_path, NOW, [], [], {"X:A 5m": "t 2"}) == {"X:A 5m": "t 2"}
