"""The morning pre-flight calls this morning's tickets still due only until the hour by which the
night's hand-over should have written them; after it they are not ready, with the cause."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
import test_command as tc

from desk import tickets


def test_command_preflight_refuses_tickets_still_missing_past_their_due_hour(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The 07:15 check after a hand-over that failed: the file is a session behind. Before seven,
    London time, it is still due; from seven it is not ready. A day no market trades is no fault."""
    tc._world(monkeypatch)
    tc._elsewhere(monkeypatch)
    (tmp_path / "desk").mkdir()

    def asked(on_file: str, at: datetime) -> tuple[str, str]:
        kept = json.dumps({"day": on_file, "tickets": []})
        (tmp_path / "desk" / tickets.TICKETS_ON).write_text(kept, encoding="utf-8")
        tc._bare(tmp_path, at, "--preflight", **tc.KEYS)
        wrong, _, ready = capsys.readouterr().out.partition(" Ready: ")
        return wrong, ready

    wrong, ready = asked("2026-12-28", datetime(2026, 12, 30, 7, 15, tzinfo=UTC))
    assert "the tickets: Stale: " in wrong, f"a failed hand-over read as ready: {ready}"
    said = wrong.partition("the tickets: Stale: ")[2].partition(";")[0]
    assert all(w in said for w in ("hand-over", "07:00", "2026-12-28", "2026-12-29")), said

    wrong, ready = asked("2026-12-28", datetime(2026, 12, 30, 6, 59, tzinfo=UTC))
    assert "the tickets: " not in wrong and "still due" in ready, wrong

    wrong, _ = asked("2027-06-07", datetime(2027, 6, 9, 6, 15, tzinfo=UTC))  # 07:15 in London
    assert "the tickets: Stale: " in wrong, "the due hour is London's, summer time too"

    wrong, _ = asked("2027-12-23", datetime(2027, 12, 28, 7, 15, tzinfo=UTC))  # New York only
    assert "the tickets: Stale: " in wrong, "one market trading is enough for a due hour"

    wrong, _ = asked("2026-12-30", datetime(2027, 1, 1, 7, 15, tzinfo=UTC))  # both markets shut
    assert "the tickets: " not in wrong, f"a shut day was made red: {wrong}"
