"""The nightly snapshot: whole copies of the databases and the ledger, the last few kept."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from desk import drills
from desk.snapshot import restore_drill, restored_whole, snapshot

START = datetime(2026, 11, 15, 1, 30, tzinfo=UTC)


def _data(root: Path) -> Path:
    (root / "daily").mkdir()
    (root / "daily" / "SPY.csv").write_text("d,c\n1,2\n", encoding="utf-8")
    for name in ("market_history.db", "market_live.db", "bars.db"):
        with closing(sqlite3.connect(root / name)) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE t (x)")
            db.execute("INSERT INTO t VALUES (?)", (name,))
            db.commit()
    (root / "desk").mkdir()
    (root / "desk" / "ledger.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    return root


def test_snapshot_copies_each_store_and_the_ledger_and_keeps_the_last_few(tmp_path: Path) -> None:
    data = _data(tmp_path)
    for night in range(4):
        made = snapshot(data, START + timedelta(days=night), keep=3)
    assert made.name == "20261118T013000Z"
    assert sorted(p.name for p in (data / "backup").iterdir()) == [
        "20261116T013000Z", "20261117T013000Z", "20261118T013000Z",
    ]  # fmt: skip
    assert sorted(p.name for p in made.iterdir()) == [
        "bars.db", "daily", "ledger.csv", "market_history.db", "market_live.db", "tally.json",
    ]  # fmt: skip
    assert (made / "daily" / "SPY.csv").read_text(encoding="utf-8") == "d,c\n1,2\n"
    with closing(sqlite3.connect(made / "bars.db")) as copy:
        assert copy.execute("SELECT x FROM t").fetchall() == [("bars.db",)]
    with closing(sqlite3.connect(made / "market_live.db")) as copy:
        assert copy.execute("SELECT x FROM t").fetchall() == [("market_live.db",)]
    assert (made / "ledger.csv").read_text(encoding="utf-8") == "a,b\n1,2\n"


def test_the_nightly_copy_leaves_the_two_newest_complete_copies_and_no_older_part_built_one(
    tmp_path: Path,
) -> None:
    data = _data(tmp_path)
    (data / "backup" / "20261101T013000Z.partial").mkdir(parents=True)
    for night in range(4):
        snapshot(data, START + timedelta(days=night))
    (data / "backup" / "20261201T013000Z.partial").mkdir()
    snapshot(data, START + timedelta(days=4))
    assert sorted(p.name for p in (data / "backup").iterdir()) == [
        "20261118T013000Z", "20261119T013000Z", "20261201T013000Z.partial",
    ]  # fmt: skip


def test_snapshot_refuses_without_a_database_or_for_a_night_already_kept(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="nothing to snapshot"):
        snapshot(tmp_path, START)
    (tmp_path / "d").mkdir()
    data = _data(tmp_path / "d")
    snapshot(data, START)
    with pytest.raises(FileExistsError, match="already kept"):
        snapshot(data, START)


def test_snapshot_copies_every_record_of_the_desk_beside_the_ledger(tmp_path: Path) -> None:
    data = _data(tmp_path)
    for name in ("records.csv", "stops.csv", "switch.csv", "checks.csv", "order_times.csv"):
        (data / "desk" / name).write_text(f"{name}\n", encoding="utf-8")
    (data / "desk" / "rehearsals").mkdir()
    (data / "desk" / "rehearsals" / "records.csv").write_text("rehearsal\n", encoding="utf-8")
    made = snapshot(data, START)
    assert sorted(p.name for p in made.glob("*.csv")) == [
        "checks.csv", "ledger.csv", "order_times.csv", "records.csv", "stops.csv", "switch.csv",
    ]  # fmt: skip
    assert (made / "records.csv").read_text(encoding="utf-8") == "records.csv\n"


def test_the_newest_copy_is_restored_and_shown_whole_and_one_missing_a_bar_is_named(
    tmp_path: Path,
) -> None:
    data = _data(tmp_path)
    with closing(sqlite3.connect(data / "market.db")) as db:
        db.execute("CREATE TABLE bar (venue, symbol, span, at)")
        db.executemany("INSERT INTO bar VALUES ('L', 'SPY', '1d', ?)", [(1,), (2,)])
        db.commit()
    made = snapshot(data, START)
    with closing(sqlite3.connect(data / "market.db")) as db:
        db.execute("INSERT INTO bar VALUES ('L', 'SPY', '1d', 3)")  # live moves on after the copy
        db.commit()
    assert restored_whole(made) == []
    with closing(sqlite3.connect(made / "market.db")) as db:
        db.execute("DELETE FROM bar WHERE at = 2")
        db.commit()
    assert restored_whole(made) == [
        "market.db bar L SPY 1d: 1 restored, 2 held when copied",
    ]
    (made / "bars.db").unlink()
    assert any(f.startswith("bars.db will not open") for f in restored_whole(made))


def test_the_nightly_copy_holds_the_order_tests_own_book_and_every_message_sent(
    tmp_path: Path,
) -> None:
    """The order tests' own book says whose shares lie at the broker, and the messages record
    what he was told: neither can be made again, so each night's copy holds both, whole."""
    data = _data(tmp_path)
    (data / "conformance").mkdir()
    book = "execution_id,order_id,symbol,quantity,price,day\ne1,o1,VUSA,1,90,2026-11-13\n"
    (data / "conformance" / "ledger.csv").write_text(book, encoding="utf-8")
    (data / "conformance" / "README.md").write_text("words", encoding="utf-8")
    (data / "desk" / "rehearsals").mkdir()
    (data / "desk" / "rehearsals" / "ledger.csv").write_text("a,b\n", encoding="utf-8")
    with closing(sqlite3.connect(data / "desk" / "messages.db")) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE messages (at, name UNIQUE, text, number)")
        db.execute("INSERT INTO messages VALUES ('2026-11-13', 'morning', 'words', 7)")
        db.commit()
    made = snapshot(data, START)
    assert (made / "conformance" / "ledger.csv").read_text(encoding="utf-8") == book
    assert not (made / "conformance" / "README.md").exists()
    with closing(sqlite3.connect(made / "messages.db")) as db:
        assert db.execute("SELECT name, number FROM messages").fetchall() == [("morning", 7)]
    assert (made / "ledger.csv").read_text(encoding="utf-8") == "a,b\n1,2\n"
    assert not (made / "rehearsals").exists()
    assert restored_whole(made) == []


def test_a_restore_that_counts_whole_is_kept_as_a_drill_and_a_broken_one_is_not(
    tmp_path: Path,
) -> None:
    """The A-GATE's restore drill (G2 (5)): the night's copy restored and counted, dated on the
    desk's record; a copy that will not restore leaves no line."""
    data = _data(tmp_path)
    made = snapshot(data, START)
    record = data / "desk" / drills.DRILLS_KEPT
    assert restore_drill(made, data / "desk", START) == []
    assert record.read_text(encoding="utf-8") == "2026-11-15,restore a backup\n"
    (made / "bars.db").write_bytes(b"not a database")
    assert restore_drill(made, data / "desk", START + timedelta(days=1))
    assert record.read_text(encoding="utf-8") == "2026-11-15,restore a backup\n"


def test_the_nightly_snapshot_holds_the_cause_the_signature_and_the_release_of_a_fall(
    tmp_path: Path,
) -> None:
    from desk.day_parts import FALL_CAUSE, FALL_RELEASE, FALL_SIGNED

    data = _data(tmp_path)
    words = {
        FALL_CAUSE: "2026-12-15 a bad week\n",
        FALL_SIGNED: "2027-01-04\n",
        FALL_RELEASE: "2027-01-05\n",
    }
    for name, said in words.items():
        (data / "desk" / name).write_text(said, encoding="utf-8")
    made = snapshot(data, START)
    held = {n: (made / n).read_text("utf-8") for n in words if (made / n).is_file()}
    assert held == words
