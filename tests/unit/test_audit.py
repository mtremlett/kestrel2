"""The audit's whole check: each price database through SQLite's integrity check, read only."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from desk import audit
from desk.snapshot import DATABASES


def test_a_corrupted_price_database_is_named_red_by_the_whole_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every database held and whole: the line names each. One locked is not checked, never
    RED; a planted garbage page names that one RED, the whole ones not; a missing one is RED;
    a missing folder raises."""
    for name in DATABASES:
        with closing(sqlite3.connect(tmp_path / name)) as db, db:
            db.execute("CREATE TABLE bar (day TEXT PRIMARY KEY, close TEXT)")
            db.executemany(
                "INSERT INTO bar VALUES (?, ?)", ((f"d{i:05}", "1.5" * 20) for i in range(900))
            )
    assert audit.whole(tmp_path) == f"4 price databases whole: {', '.join(DATABASES)}"
    monkeypatch.setattr(audit, "WAIT", 0.01)
    with closing(sqlite3.connect(tmp_path / "market.db", isolation_level=None)) as writer:
        writer.execute("BEGIN EXCLUSIVE")
        with pytest.raises(OSError, match=r"^market\.db not checked whole: database is locked"):
            audit.whole(tmp_path)
    with (tmp_path / "bars.db").open("r+b") as raw:
        raw.seek(4096 * 3 + 200)
        raw.write(b"\xff" * 600)
    with pytest.raises(audit.Broken, match=r"^price databases not whole: bars\.db RED: ") as red:
        audit.whole(tmp_path)
    assert "market" not in str(red.value)
    (tmp_path / "market.db").unlink()
    with pytest.raises(audit.Broken, match=r"market\.db RED: missing; bars\.db RED: "):
        audit.whole(tmp_path)
    with pytest.raises(FileNotFoundError, match="no data folder"):
        audit.whole(tmp_path / "missing")
