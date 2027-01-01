"""command - the morning pre-flight says each judged strategy's ticket with its lines, and names
the lines none of which is bought today because their strategy's prices were late."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import test_command as tc

from desk import halt, tickets


def _row(strategy: str, symbols: list[str], **more: str) -> dict[str, object]:
    return {
        "strategy": strategy,
        "tier": "passed",
        "symbols": symbols,
        "answer": {"verdict": "pass"},
        "judged": tickets.DOLLARS,
        **more,
    }


def test_command_preflight_names_each_tickets_lines_and_those_late_for_their_prices(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Mon 16 Nov, tickets of Friday's close: one strategy on two lines, one on a line whose
    prices were late, its lines those of Thursday, and one that wants no line."""
    tc._world(monkeypatch)
    desk = tmp_path / "desk"
    desk.mkdir()
    rows = [
        _row("trend-a", ["SPY", "QQQ"]),
        _row("swing-b", ["GLD"], late="2026-11-12"),
        _row("quiet-c", []),
    ]
    kept = json.dumps({"day": "2026-11-13", "tickets": rows})
    (desk / tickets.TICKETS_ON).write_text(kept, encoding="utf-8")
    assert tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 0
    said = capsys.readouterr().out.partition("the tickets: ")[2].partition("; halts: ")[0]
    assert "trend a" in said and "SPY" in said and "QQQ" in said, f"lines unnamed: {said}"
    swing = said.partition("swing b")[2].partition("quiet c")[0]
    assert "GLD" in swing and "late" in swing and "2026-11-12" in swing, f"late unnamed: {said}"
    assert "none bought" in swing, f"a late line is said as if it could be bought: {said}"
    assert "late" not in said.partition("swing b")[0], said
    assert "no line" in said.partition("quiet c")[2], said
    assert not halt.in_force(desk), "the tickets called a halt"
