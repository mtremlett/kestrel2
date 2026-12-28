"""A restore drill is owed often enough for the A-GATE's thirty days."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from desk import records_kept

LAST = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


def test_a_restore_is_owed_again_before_the_last_one_is_thirty_days_old(tmp_path: Path) -> None:
    """One drill logged: none owed 27 days on, one owed 28 days on."""
    log = tmp_path / records_kept.FIRST / records_kept.DRILLS
    log.parent.mkdir(parents=True)
    log.write_text(f"restored {LAST.strftime(records_kept.STAMP)}\n", "utf-8")
    assert not records_kept.drill_due(tmp_path, LAST + timedelta(days=27))
    assert records_kept.drill_due(tmp_path, LAST + timedelta(days=28))
