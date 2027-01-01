"""The morning pre-flight says this morning's tickets are still due, before London opens, and
calls them stale only from the open on, or when they are older."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
import test_command as tc

from desk import tickets


def test_tickets_still_due_this_morning_are_not_called_stale_before_london_opens(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Wed 30 Dec 07:47 the check read the tickets of the 28th, the 29th's not yet handed, and
    went red; they arrived by 08:05. After the open, or a session older, is still not ready."""
    tc._world(monkeypatch)
    tc._elsewhere(monkeypatch)
    (tmp_path / "desk").mkdir()

    def asked(day: int, hour: int, minute: int) -> tuple[str, str]:
        kept = json.dumps({"day": f"2026-12-{day}", "tickets": []})
        (tmp_path / "desk" / tickets.TICKETS_ON).write_text(kept, encoding="utf-8")
        at = datetime(2026, 12, 30, hour, minute, tzinfo=UTC)
        tc._bare(tmp_path, at, "--preflight", **tc.KEYS)
        wrong, _, ready = capsys.readouterr().out.partition(" Ready: ")
        return wrong, ready

    wrong, ready = asked(28, 6, 59)
    assert "the tickets: " not in wrong, f"tickets still due were called a fault: {wrong}"
    said = ready.partition("the tickets: ")[2].partition(";")[0]
    assert all(word in said for word in ("due", "2026-12-28", "2026-12-29", "none buys")), said
    for late in ((28, 8, 0), (24, 7, 47)):
        assert "the tickets: Stale: " in asked(*late)[0], late
