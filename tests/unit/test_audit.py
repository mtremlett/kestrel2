"""The audit's whole check: each price database through SQLite's integrity check, read only."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from desk.audit import Broken, whole


def test_a_corrupted_price_database_is_named_red_by_the_whole_check(tmp_path: Path) -> None:
    """Two databases held, one with a planted garbage page: that one is named RED, the whole
    one is not; with both whole the line names both; an empty or missing folder raises."""
    for name in ("market.db", "bars.db"):
        with closing(sqlite3.connect(tmp_path / name)) as db, db:
            db.execute("CREATE TABLE bar (day TEXT PRIMARY KEY, close TEXT)")
            db.executemany(
                "INSERT INTO bar VALUES (?, ?)", ((f"d{i:05}", "1.5" * 20) for i in range(900))
            )
    assert whole(tmp_path) == "2 price databases whole: market.db, bars.db"
    with (tmp_path / "bars.db").open("r+b") as raw:
        raw.seek(4096 * 3 + 200)
        raw.write(b"\xff" * 600)
    with pytest.raises(Broken, match=r"^price databases not whole: bars\.db RED: ") as red:
        whole(tmp_path)
    assert "market.db" not in str(red.value)
    (tmp_path / "none").mkdir()
    for empty in (tmp_path / "none", tmp_path / "missing"):
        with pytest.raises(FileNotFoundError, match="no price database"):
            whole(empty)
