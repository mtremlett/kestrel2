"""The audit's whole check: each price database through SQLite's integrity check, read only."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import audit, bars, collector, listing
from desk.lines import LINES, POLLED_LINES, Line
from desk.snapshot import DATABASES
from desk.store import Bar
from desk.store import _clean as store_clean

DAY = date(2026, 12, 8)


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


def _canary_store(root: Path, told: dict[str, str]) -> None:
    """A store holding SPY's and QQQ's close of DAY at 600, and the collector's `told` closes."""
    with bars.writing(root / bars.LIVE, bars.Source.IBKR) as held:
        for symbol in ("SPY", "QQQ"):
            line = next(x for x in LINES if x.symbol == symbol)
            held.days(line, [Bar(DAY, *(Decimal(600),) * 4, 1000)])
    with closing(sqlite3.connect(root / bars.HISTORY)) as db, db:
        for table in collector.SCHEMA:
            db.execute(table)
        for symbol, close in told.items():
            db.execute(
                "INSERT INTO fact VALUES (?, ?, ?, ?, ?)",
                (collector.PRICE, "tiingo", symbol, str(DAY), close),
            )


def test_a_canary_close_apart_from_its_second_source_is_red_naming_both(tmp_path: Path) -> None:
    """All lines agree within the store's tolerance: green with the count. A planted 3% gap is
    RED naming the line and both prices; no second opinion is UNKNOWN, never green."""
    _canary_store(tmp_path, {"SPY": "600.5", "QQQ": "600"})
    assert audit.canary(tmp_path, DAY) == "canary green: 2 lines agree on 2026-12-08"
    _canary_store(tmp_path / "gap", {"SPY": "618", "QQQ": "600"})
    with pytest.raises(
        audit.Broken, match=r"canary RED: SPY 2026-12-08 store 600.0000 against tiingo 618"
    ):
        audit.canary(tmp_path / "gap", DAY)
    _canary_store(tmp_path / "none", {})
    with pytest.raises(audit.Unknown, match="no second opinion for 2026-12-08"):
        audit.canary(tmp_path / "none", DAY)


def test_a_canary_close_in_pence_is_read_in_the_unit_the_broker_lists_its_line_in(
    tmp_path: Path,
) -> None:
    """21 Dec 2026: SGLN's 5534 pence beside the store's 55.39 pounds halted buying. By the
    broker's kept unit it agrees, as VUAG in pounds does; a store a hundred times out, a pounds
    line told in pence, or a pence line with no kept unit stays RED."""
    kept = tmp_path / "desk" / listing.KEPT / "2026-12-08.json"
    kept.parent.mkdir(parents=True)
    row = {"contract": "1", "exchange": "LSEETF", "steps": [["0", "0.01"]]}
    rows = {"SGLN": row | {"magnifier": 100}, "VUAG": row | {"magnifier": 1}}
    kept.write_text(json.dumps(rows), encoding="utf-8")
    _canary_store(tmp_path, {"SGLN": "5534", "VUAG": "110.68"})

    def store(symbol: str, close: str) -> None:
        line = next(x for x in LINES if x.symbol == symbol)
        with bars.writing(tmp_path / bars.LIVE, bars.Source.IBKR) as held:
            held.days(line, [Bar(DAY, *(Decimal(close),) * 4, 1000)])

    store("SGLN", "55.39")
    store("VUAG", "110.64")
    assert audit.canary(tmp_path, DAY) == "canary green: 2 lines agree on 2026-12-08"
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as db, db:
        db.execute("UPDATE fact SET value = '11068' WHERE subject = 'VUAG'")
    with pytest.raises(audit.Broken, match=r"^canary RED: VUAG 2026-12-08 store \S+ against"):
        audit.canary(tmp_path, DAY)
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as db, db:
        db.execute("UPDATE fact SET value = '110.68' WHERE subject = 'VUAG'")
        db.execute("UPDATE fact SET value = '55.34' WHERE subject = 'SGLN'")
    with pytest.raises(audit.Broken, match=r"^canary RED: SGLN 2026-12-08 store 55\.39"):
        audit.canary(tmp_path, DAY)
    kept.unlink()
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as db, db:
        db.execute("UPDATE fact SET value = '5534' WHERE subject = 'SGLN'")
    with pytest.raises(audit.Broken, match=r"^canary RED: SGLN 2026-12-08 store 55\.39"):
        audit.canary(tmp_path, DAY)


def test_a_second_audit_with_nothing_changed_reads_no_lines_bars(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A second audit with nothing changed answers the same line and reads no line's bars; one
    restated line is read again alone; a changed rule reads every line."""
    store, ten = tmp_path / "bars.db", Decimal(10)
    days = [Bar(DAY - timedelta(n), ten, ten + 1, ten - 1, ten, 5) for n in range(4)]
    with bars.writing(store) as round_:
        for line in LINES[:3]:
            round_.daily(line, days)
    first, read = audit.audit(store), []

    def spy(path: Path, line: Line) -> tuple[Bar, ...]:
        read.append(line)
        return bars.daily(path, line)

    monkeypatch.setattr("desk.audit.daily", spy)
    assert audit.audit(store) == first
    assert read == []
    with bars.writing(store) as round_:
        round_.daily(LINES[1], [replace(days[0], close=ten + 1, high=ten + 2)])
    assert audit.audit(store) == first
    assert read == [LINES[1]]
    monkeypatch.setattr(audit, "_rules", lambda: "another rule")
    audit.audit(store)
    assert len(read) == 4
    (store.with_name("audit_lines.json")).write_text('{"rules": "x"', encoding="utf-8")
    assert audit.audit(store) == first
    assert len(read) == 7


def test_a_studied_leveraged_line_is_audited_on_its_own_facts_never_as_a_plain_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A held three-times studied line's real 30% day is no fault, and it is judged as the
    master's three-times line; a ticker the master does not hold is judged as a plain one."""
    store, ten, up = tmp_path / "bars.db", Decimal(10), Decimal(13)
    days = [Bar(DAY - timedelta(n), ten, ten + 1, ten - 1, ten, 5) for n in (11, 8, 7, 6)]
    days += [Bar(DAY - timedelta(n), ten, up + 1, ten - 1, up, 5) for n in (5, 4, 1, 0)]
    studied = next(x for x in POLLED_LINES if x.symbol == "3AMD")
    with bars.writing(store) as round_:
        round_.daily(studied, days)
        round_.daily(replace(studied, symbol="ZZZZ", leverage=1), days)
    judged: list[Line] = []

    def spy(line: Line, *rest: Any) -> Any:
        judged.append(line)
        return store_clean(line, *rest)

    monkeypatch.setattr("desk.audit.cleaned", spy)
    assert audit._audited(store, "LSE", "3AMD", bars.DAILY) == (8, [])
    audit._audited(store, "LSE", "ZZZZ", bars.DAILY)
    assert [(x.symbol, x.leverage) for x in judged] == [("3AMD", 3), ("ZZZZ", 1)]
    assert judged[0] is studied


def test_one_lines_daily_bars_are_judged_once_however_many_spans_it_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """21 December, 12:16: the audit was ended at its three hours, a line's daily bars judged again
    for each of the eight spans it holds beside them. One judging; the counts as they were."""
    store, ten = tmp_path / bars.LIVE, Decimal(10)
    days = [Bar(DAY - timedelta(n), ten, ten + 1, ten - 1, ten, 5) for n in range(4)]
    with bars.writing(store) as round_:
        round_.daily(LINES[0], days)
        for span in ("1m", "10m", "1h", "4h"):
            round_.timed(LINES[0], span, ())
    read: list[Line] = []

    def spy(path: Path, line: Line) -> tuple[Bar, ...]:
        read.append(line)
        return bars.daily(path, line)

    monkeypatch.setattr("desk.audit.daily", spy)
    said = audit.audit(store)
    assert read == [LINES[0]]
    assert said.startswith("bars audit: 5 lines, 20 bars, 0 faults")
    assert audit.audit(store) == said and read == [LINES[0]]
