"""A store pass finds each line's first day and first hole by the store's key, never by reading
every bar: at 10 GB that took over 55 minutes, so each pass of 25 Dec was ended unfinished."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from desk import bars, store_fill
from desk.spans import DAILY

MONDAY = date(2026, 12, 14)


@pytest.fixture
def home(tmp_path: Path) -> Path:
    """MMM: 15m bars on Monday, Tuesday and Friday, a daily bar on each day but Thursday."""
    noon = [datetime(2026, 12, d, 12, tzinfo=UTC) for d in (14, 15, 18)]
    short = [int(t.timestamp()) + s for t in noon for s in (0, 900)]
    days = [MONDAY.toordinal() + n for n in (-900, 0, 1, 2, 4)]
    for name in (bars.LIVE, bars.HISTORY):
        with closing(sqlite3.connect(tmp_path / name)) as db, db:
            key = "venue TEXT, symbol TEXT, span TEXT"
            db.execute(f"CREATE TABLE held ({key}, PRIMARY KEY (venue, symbol, span))")
            db.execute(
                f"CREATE TABLE bar ({key}, at INTEGER, PRIMARY KEY (venue, symbol, span, at))"
            )
            rows = [("15m", at) for at in short] + [(DAILY, at) for at in days]
            db.executemany("INSERT INTO bar VALUES ('US', 'MMM', ?, ?)", rows)
            db.executemany(
                "INSERT INTO held VALUES ('US', 'MMM', ?)", [("15m",), (DAILY,), ("1m",)]
            )
    return tmp_path


def test_the_first_day_and_the_first_hole_are_found(home: Path) -> None:
    """Wednesday traded with no 15m bar; Thursday never traded; the bare 1m row holds nothing."""
    assert store_fill.firsts(home) == {("US", "MMM"): {"15m": MONDAY}}
    assert store_fill.holes(home) == {("US", "MMM"): {"15m": MONDAY + timedelta(days=2)}}


def test_no_query_reads_the_whole_bar_table(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plans: list[str] = []
    both = store_fill._both

    def seen(at: Path, sql: str, *args: Any) -> list[Any]:
        with closing(sqlite3.connect(at / bars.HISTORY)) as db:
            plans.extend(row[3] for row in db.execute(f"EXPLAIN QUERY PLAN {sql}", args))
        return both(at, sql, *args)

    monkeypatch.setattr(store_fill, "_both", seen)
    store_fill.firsts(home), store_fill.holes(home)
    assert any("SEARCH" in p for p in plans)
    assert not [p for p in plans if p.startswith(("SCAN bar", "SCAN b "))]


def test_the_hole_search_told_a_checked_day_walks_only_later_days(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Told Tuesday was checked, the walk reads no short bar up to it, yet finds Wednesday."""
    tuesday = MONDAY + timedelta(days=1)
    read: list[Any] = []
    both = store_fill._both

    def seen(at: Path, sql: str, *args: Any) -> list[Any]:
        rows = both(at, sql, *args)
        read.extend(r for r in rows if r[2] != DAILY)
        return rows

    monkeypatch.setattr(store_fill, "_both", seen)
    found = store_fill.holes(home, since=tuesday)
    assert found == {("US", "MMM"): {"15m": MONDAY + timedelta(days=2)}}
    end = int(datetime(2026, 12, 16, tzinfo=UTC).timestamp())
    assert not [r for r in read if r[-1] is not None and r[-1] < end]


def test_a_hole_told_a_checked_day_is_never_before_the_spans_first_bar(home: Path) -> None:
    """MMM's 15m starts Monday; told a day before it, a daily-only day earlier is no hole."""
    before = MONDAY - timedelta(days=1000)
    assert store_fill.holes(home, since=before) == {("US", "MMM"): {"15m": MONDAY + timedelta(2)}}


def test_a_first_bar_held_in_the_long_database_is_the_lines_first_bar(home: Path) -> None:
    """The long database holds Monday to Friday's 15m; the live one only a later day's."""
    with closing(sqlite3.connect(home / bars.LIVE)) as db, db:
        db.execute("DELETE FROM bar WHERE span = '15m'")
        later = int(datetime(2026, 12, 21, 12, tzinfo=UTC).timestamp())
        db.execute("INSERT INTO bar VALUES ('US', 'MMM', '15m', ?)", (later,))
    found = store_fill.holes(home, since=MONDAY + timedelta(days=1))
    assert found == {("US", "MMM"): {"15m": MONDAY + timedelta(days=2)}}


def test_a_first_bar_in_both_databases_is_the_earlier_one(home: Path) -> None:
    """The long database starts at Friday's 15m, the live one at Monday's: Wednesday is a hole."""
    friday = int(datetime(2026, 12, 18, tzinfo=UTC).timestamp())
    with closing(sqlite3.connect(home / bars.HISTORY)) as db, db:
        db.execute("DELETE FROM bar WHERE span = '15m' AND at < ?", (friday,))
    found = store_fill.holes(home, since=MONDAY - timedelta(days=1))
    assert found == {("US", "MMM"): {"15m": MONDAY + timedelta(days=2)}}
