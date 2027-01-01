"""The fast store: what is written is read back exactly, in whole rounds, by one writer and
many readers, and it is held to the three benchmarks the operator's need set (DAT-04). Each
evening's five-minute bars enter through the daily store's checks, for good (DAT-11)."""

from __future__ import annotations

import ast
import itertools
import os
import re
import sqlite3
import subprocess
import sys
import threading
import timeit
from collections.abc import Callable, Iterator
from contextlib import closing
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import audit, bars, bars_read, bars_schema
from desk.bars import Five, Source
from desk.bars_form import form
from desk.bars_schema import MARK_ALL
from desk.lines import LINES, REFERENCE, TAG, YARDSTICK, Line
from desk.spans import Timed
from desk.store import Bar, Refused

US, UK = Line("BA", "US", "USD", 1), Line("BA", "LSE", "GBP", 1)  #: one symbol, two companies
NOON = datetime(2026, 11, 13, 12, 0, tzinfo=UTC)
NEXT, ELSEWHERE = NOON + timedelta(minutes=5), timezone(timedelta(hours=1))
TICK = timedelta(microseconds=1)
ODD = (Decimal("1E+3"), Decimal("123456.7890"), Decimal("0.0001"), Decimal("0.10"))
#: A daily bar and a five-minute bar that the store keeps under one number, each in its span.
TWINS = (Bar(date.fromordinal(600), *ODD, 1), Five(bars.EPOCH + timedelta(seconds=600), *ODD, 2))
#: The benchmarks, in seconds, set on 13 November 2026 before the store was written.
ROUND, WEEK, HISTORY = 1.0, 0.050, 0.200


def _days(count: int) -> tuple[Bar, ...]:
    return tuple(Bar(date(2000, 1, 3) + timedelta(n), *ODD, 900 + n) for n in range(count))


def _fives(count: int) -> tuple[Five, ...]:
    """A line's newest five-minute bars up to NOON, a Friday, oldest first: 102 each weekday,
    from 08:00 to 16:30 UTC, as London trades."""
    marks = (NOON - timedelta(minutes=5 * n) for n in itertools.count())
    traded = (m for m in marks if m.weekday() < 5 and time(8) <= m.time() < time(16, 30))
    starts = reversed(list(itertools.islice(traded, count)))
    return tuple(Five(start, *ODD, 7 + n) for n, start in enumerate(starts))


def test_the_store_is_two_databases_long_and_short_and_no_other_file(tmp_path: Path) -> None:
    store = tmp_path / bars.LIVE
    with bars.writing(store) as round_:
        round_.daily(US, _days(3))
        round_.five(US, _fives(3))
    assert sorted(file.name for file in tmp_path.iterdir()) == [bars.HISTORY, bars.LIVE]
    for name, span in ((bars.HISTORY, bars.DAILY), (bars.LIVE, bars.FIVE)):
        with closing(sqlite3.connect(tmp_path / name)) as held:
            assert held.execute("SELECT DISTINCT span FROM bar").fetchall() == [(span,)]


def test_total_return_holds_dividend_events_and_splits(tmp_path: Path) -> None:
    """A reference series' total return is its twin as the archive adjusts it (each day scaled
    by the events after it): a dividend's day keeps the payout, a split's day shows no fall,
    while its price history shows both. The yardstick, which accumulates, is read as held."""
    store, ref = tmp_path / "bars.db", REFERENCE[0]
    paid, ratio, raw = Decimal(2), Decimal(2), (Decimal(100), Decimal(99), Decimal(50))
    factors = ((1 - paid / raw[0]) / ratio, 1 / ratio, Decimal(1))  # ex-dividend day 2, 2:1 day 3
    held = [Bar(date(2026, 3, 2 + n), *(close,) * 4, 900) for n, close in enumerate(raw)]
    twin = [
        replace(bar, open=bar.close * f, high=bar.close * f, low=bar.close * f, close=bar.close * f)
        for bar, f in zip(held, factors, strict=True)
    ]
    with bars.writing(store) as round_:
        round_.daily(ref, held)
        round_.daily(replace(ref, symbol=ref.symbol + TAG), twin)
        round_.daily(YARDSTICK, held)
        round_.daily(replace(YARDSTICK, symbol=YARDSTICK.symbol + TAG), twin)
    total = [bar.close for bar in bars.total_return(store, ref)]
    assert total[1] / total[0] == raw[1] / (raw[0] - paid)  # the payout kept
    assert total[2] / total[1] == raw[2] * ratio / raw[1]  # the split unseen
    assert [bar.close for bar in bars.daily(store, ref)] == list(raw)  # the price shows both
    assert bars.total_return(store, YARDSTICK) == bars.daily(store, YARDSTICK) == tuple(held)


def test_what_is_written_is_read_back_exactly_and_each_line_apart(tmp_path: Path) -> None:
    store, days, fives = tmp_path / "bars.db", _days(30), _fives(30)
    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.daily(US, days[::-1])
        round_.five(US, fives[::-1])
        round_.daily(UK, (*days[:3], TWINS[0], Bar(date.max, *ODD, 3)))
        round_.five(UK, TWINS[1:])
    assert bars.daily(store, US) == days
    assert bars.daily(store, UK) == (TWINS[0], *days[:3], Bar(date.max, *ODD, 3))
    assert bars.five(store, US, fives[0].start, NEXT) == fives
    assert bars.five(store, US, fives[10].start, fives[20].start) == fives[10:20]
    assert bars.five(store, US, fives[9].start + TICK, fives[19].start + TICK) == fives[10:20]
    assert bars.five(store, UK, bars.EPOCH, NEXT) == TWINS[1:]
    read = bars.five(store, US, NOON, NEXT)[0]
    assert read.start.utcoffset() == timedelta(0)
    assert [str(p) for p in (read.open, read.high, read.low, read.close)] == [form(p) for p in ODD]
    with closing(sqlite3.connect(store)) as held:
        assert held.execute("PRAGMA journal_mode").fetchone() == ("wal",)


def test_a_history_is_joined_by_day_and_five_minute_bars_gather(tmp_path: Path) -> None:
    store, days, fives = tmp_path / "bars.db", _days(30), _fives(30)
    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.daily(US, days)
        round_.daily(UK, days)
        round_.five(US, fives[:20])
        round_.five(UK, fives[:20])
    corrected = replace(fives[19], close=Decimal("9.5"))
    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.daily(US, days[5:])
        round_.five(US, (corrected, *fives[20:]))
    assert bars.daily(store, US) == days  # the 25 days it no longer gives stand
    assert bars.five(store, US, fives[0].start, NEXT) == (*fives[:19], corrected, *fives[20:])
    assert (bars.daily(store, UK), bars.five(store, UK, fives[0].start, NEXT)) == (days, fives[:20])
    with bars.writing(store, Source.ARCHIVE) as round_:
        with pytest.raises(ValueError, match="BA on US: its history gives a day twice"):
            round_.daily(US, (*days[:9], replace(days[0], volume=1)))
        round_.daily(UK, days[:9])
    assert (bars.daily(store, US), bars.daily(store, UK)) == (days, days)


def test_a_short_call_never_loses_a_held_day_a_change_is_corrected_and_a_withdrawal_is_marked(
    tmp_path: Path,
) -> None:
    store, days = tmp_path / "bars.db", _days(4000)
    with bars.writing(store) as round_:
        round_.daily(US, days)
    changed = replace(days[-1], close=Decimal("0.2"))
    with bars.writing(store, Source.IBKR) as round_:  # the broker's recent 21 days, one changed
        round_.daily(US, (*days[-21:-1], changed), withdrawn=[days[-2].day, days[5].day])
    shown = {b.day: b for b in bars.daily(store, US)}
    assert len(shown) == 3999 and days[5].day not in shown and shown[days[-1].day] == changed
    assert days[-2].day in shown  # given again in the same call: not withdrawn
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as raw:
        assert raw.execute("SELECT count(*) FROM bar").fetchone() == (4000,)  # no row deleted
        assert raw.execute("SELECT close, source, replaced_by FROM correction").fetchall() == [
            ("0.1000", "archive", "IBKR paper")
        ]
    with bars.writing(store) as round_:
        round_.daily(US, [other := replace(days[5], volume=7)])  # another answer: back
    assert other in bars.daily(store, US)


def test_a_store_made_before_withdrawals_is_read_and_gains_the_table(tmp_path: Path) -> None:
    store, days = tmp_path / "bars.db", _days(5)
    with bars.writing(store) as round_:
        round_.daily(US, days)
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as old:
        old.execute("DROP TABLE withdrawn")
    assert bars.daily(store, US) == days
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as raw:
        assert raw.execute("SELECT count(*) FROM withdrawn").fetchone() == (0,)


def test_the_broker_replaced_days_are_read_by_the_corrections_index_never_a_scan(
    tmp_path: Path,
) -> None:
    store, days = tmp_path / "bars.db", _days(3)
    with bars.writing(store, Source.IBKR) as round_:
        round_.daily(US, days)
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as old:  # made before the index
        old.execute("DROP INDEX IF EXISTS correction_key")
    assert bars.moved_off(store, US) == []  # the first open gains it
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as raw:
        plan = [row[-1] for row in raw.execute("EXPLAIN QUERY PLAN " + bars.OFF_IBKR, (0,) * 5)]
    assert plan[0].startswith("SEARCH k USING INDEX correction_key"), plan
    assert not [step for step in plan if step.startswith("SCAN")], plan


def test_a_bar_is_kept_with_its_source_and_only_a_fresh_source_restates(tmp_path: Path) -> None:
    store, fives, one = tmp_path / "bars.db", _fives(2), ("1",) * 4
    with closing(sqlite3.connect(store)) as before:  # a store made before sources were kept
        before.execute(bars.SCHEMA[0].replace(" source TEXT NOT NULL,", ""))
        first = ("LSE", "BA", bars.FIVE, bars._seconds(fives[0].start), *one, 1)
        before.execute(bars.ADD.replace(", ?)", ")"), first)
        before.commit()
    held = Five(fives[0].start, Decimal(1), Decimal(1), Decimal(1), Decimal(1), 1)
    near, far = replace(held, close=Decimal("1.0001")), replace(fives[1], close=Decimal("0.2"))
    with bars.writing(store, Source.MATRICES) as round_:
        assert round_.apart(UK, [near, fives[1]]) == (1, 0)  # within a vendor's rounding
        assert round_.five(UK, [near, fives[1]]) == 1  # the moment held stays as it is
        over = replace(held, close=Decimal("1.00011"))
        assert round_.apart(UK, [over]) == (1, 1)
        with pytest.raises(ValueError, match="Stooq matrices is no fresh source"):
            round_.daily(UK, _days(1))
        assert round_.days(UK, _days(1)) == 1  # a day that holds none is filled
    assert bars.sources(store, UK, bars.FIVE) == {Source.ARCHIVE: 1, Source.MATRICES: 1}
    with bars.writing(store, Source.ARCHIVE) as round_:
        assert round_.apart(UK, [far, held]) == (1, 1)
        assert round_.five(UK, [far]) == 1
        assert round_.days(UK, [replace(_days(1)[0], volume=9)]) == 1  # a fresh bar takes the day
    assert bars.five(store, UK, bars.EPOCH, NEXT) == (held, far)
    assert bars.sources(store, UK, bars.FIVE) == {Source.ARCHIVE: 2}
    assert bars.sources(store, UK, bars.DAILY) == {Source.ARCHIVE: 1}


def test_an_archive_restates_its_own_daily_bars_and_another_sources_stand(tmp_path: Path) -> None:
    store, days = tmp_path / "bars.db", _days(5)
    with bars.writing(store, Source.MTT_DB) as round_:
        round_.days(UK, days[:3])
    with bars.writing(store) as round_:
        round_.daily(UK, days[2:])  # its bar takes the day it shares with the old database
    assert bars.sources(store, UK, bars.DAILY) == {Source.MTT_DB: 2, Source.ARCHIVE: 3}
    with bars.writing(store) as round_:
        round_.daily(UK, days[3:])  # a day it no longer gives stands too
    assert bars.daily(store, UK) == days


def test_a_month_from_the_french_library_is_written_and_read_back_under_its_own_source(
    tmp_path: Path,
) -> None:
    store, month = tmp_path / "bars.db", _days(1)
    with bars.writing(store, Source.FRENCH) as round_:
        assert round_.days(UK, month) == 1
    assert bars.daily(store, UK) == month
    assert bars.sources(store, UK, bars.DAILY) == {Source.FRENCH: 1}
    assert Source.FRENCH.value == "Kenneth French's data library"


def test_a_reader_sees_only_whole_rounds_and_a_second_writer_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, days, fives = tmp_path / "bars.db", _days(30), _fives(30)
    monkeypatch.setattr(bars, "WAIT", 0.05)
    for _ in range(2):  # in the first round, and after it failed
        with (
            pytest.raises(RuntimeError, match="the first fails"),
            bars.writing(store, Source.ARCHIVE),
        ):
            with pytest.raises(FileNotFoundError, match="no round"):
                bars.daily(store, US)
            raise RuntimeError("the first fails")
    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.daily(US, days[:5])
    with (
        pytest.raises(RuntimeError, match="the round fails"),
        bars.writing(store, Source.ARCHIVE) as round_,
    ):
        round_.daily(US, days)
        round_.five(US, fives)
        assert bars.daily(store, US) == days[:5]
        with (
            pytest.raises(bars.NoRound, match="no round begun: database is locked"),
            bars.writing(store, Source.ARCHIVE) as second,  # refused at its first use of a held one
        ):
            second.five(US, fives)
        raise RuntimeError("the round fails")
    assert bars.daily(store, US) == days[:5]

    def dropped(_bar: Bar) -> Bar:
        round_._held[bars.DAILY].rollback()  # as SQLite itself does to a round when the disk fills
        raise OSError("the disk is full")

    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.five(US, fives)
        round_.days(US, days[:1])  # the round holds the daily database when SQLite drops it
        with pytest.raises(OSError, match="the disk is full"):
            round_.daily(US, map(dropped, days))
        with pytest.raises(bars.NoRound, match="dropped this round"):
            round_.five(US, fives)
    with pytest.raises(LookupError, match="five-minute bars for BA on US"):
        bars.five(store, US, fives[0].start, NEXT)


def test_a_round_refused_by_a_held_store_names_the_round_that_holds_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = tmp_path / bars.LIVE
    monkeypatch.setattr(bars, "WAIT", 0.05)
    monkeypatch.setattr(os, "getpid", lambda: 4242)
    with bars.writing(store, Source.ARCHIVE) as first:
        first.five(US, _fives(2))
        with (
            pytest.raises(bars.NoRound, match=r"held by: pid 4242 job .* source archive"),
            bars.writing(store, Source.ARCHIVE) as second,
        ):
            second.five(US, _fives(2))
        for file in bars.files(store).values():
            file.with_name(file.name + ".holder").unlink()  # a hold with no note beside it
        with (
            pytest.raises(bars.NoRound, match=r"held by: holder unknown"),
            bars.writing(store, Source.ARCHIVE) as second,
        ):
            second.five(US, _fives(2))
    assert not list(tmp_path.glob("*.holder"))  # the round's end cleared its notes


def test_a_store_an_opener_is_migrating_names_that_opener_as_its_holder_to_a_refused_round(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = tmp_path / bars.LIVE
    with bars.writing(store) as round_:
        round_.five(US, _fives(2))
    with closing(sqlite3.connect(store)) as old:  # a store made before its days were marked
        old.execute("DROP TABLE changed")
    seen: list[str] = []
    real = sqlite3.connect

    class Spy(sqlite3.Connection):
        def execute(self, sql: str, *rest: Any) -> sqlite3.Cursor:
            if sql == MARK_ALL:  # the migration holds the write lock: who does the note say?
                seen.append(bars.holder(store))
            return super().execute(sql, *rest)

    monkeypatch.setattr(bars, "WAIT", 0.05)
    monkeypatch.setattr(
        sqlite3,
        "connect",
        lambda *a, **k: real(*a, **k, factory=Spy) if a[0] == store else real(*a, **k),
    )
    bars.opened(store).close()
    assert len(seen) == 1 and re.fullmatch(r"pid \d+ job .* source migration", seen[0])
    assert not list(tmp_path.glob("*.holder"))  # its commit cleared the note


def test_a_holder_note_is_left_while_a_reader_holds_the_old_one_open_and_the_next_holder_is_never_refused(  # noqa: E501 - the check is named by the card
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = tmp_path / bars.LIVE
    real = Path.unlink

    def unlink(self: Path, missing_ok: bool = False) -> None:
        if self.suffix == ".holder":  # Windows: a file a reader holds open cannot go
            raise PermissionError(f"{self} is held open by a reader")
        real(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", unlink)
    with bars.writing(store, Source.ARCHIVE) as first:
        first.five(US, _fives(2))
    notes = list(tmp_path.glob("*.holder"))
    assert notes and all(note.read_text(encoding="utf-8") == "" for note in notes)
    assert bars.holder(bars.files(store)[bars.FIVE]) == "holder unknown"
    with bars.writing(store, Source.ARCHIVE) as second:  # the next holder is not refused
        second.five(US, _fives(2))
        assert "source archive" in bars.holder(bars.files(store)[bars.FIVE])


def test_a_rounds_holder_note_is_cleared_only_after_its_hold_is_released(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = tmp_path / bars.LIVE
    tries: list[str] = []  # the note goes at the block's end, the hold still ours: no next holder's
    real = Path.unlink

    def unlink(self: Path, missing_ok: bool = False) -> None:
        if self.suffix == ".holder":  # a second writer's try, at the moment the note goes
            with closing(sqlite3.connect(self.with_suffix(""), timeout=0)) as other:
                try:
                    other.execute("BEGIN IMMEDIATE")
                    other.execute("ROLLBACK")
                    tries.append("free")
                except sqlite3.OperationalError as refusal:
                    tries.append(str(refusal))
        real(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", unlink)
    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.five(US, _fives(2))
    assert tries and set(tries) == {"database is locked"}


def test_a_round_a_migration_and_a_roll_hold_the_store_one_way_and_a_tag_that_cannot_be_written_ends_none(  # noqa: E501 - the check is named by the card
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = tmp_path / bars.LIVE
    real = Path.write_text

    def write_text(self: Path, data: str, *a: Any, **k: Any) -> int:
        if self.suffix == ".holder":
            raise PermissionError(f"{self} is held open by a reader")
        return real(self, data, *a, **k)

    monkeypatch.setattr(Path, "write_text", write_text)
    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.five(US, _fives(2))
    assert bars.five(store, US, _fives(2)[0].start, NEXT)


def test_a_reader_opening_a_store_a_writer_holds_reads_at_once_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = tmp_path / bars.LIVE
    with bars.writing(store) as round_:
        round_.five(US, _fives(3))
    with closing(sqlite3.connect(store)) as old:  # a short database made before the marks
        old.executescript("DROP TABLE changed; DROP TABLE rolled")
    with closing(sqlite3.connect(store)) as old:
        before = old.execute("SELECT name FROM sqlite_master ORDER BY name").fetchall()
    monkeypatch.setattr(bars, "WAIT", 0.2)
    with closing(sqlite3.connect(store, isolation_level=None)) as holder:
        holder.execute("BEGIN IMMEDIATE")  # a writer's round, open
        began = timeit.default_timer()
        shown = bars.five(store, US, _fives(3)[0].start, NEXT)
        assert timeit.default_timer() - began < 0.2 and len(shown) == 3
        holder.execute("ROLLBACK")
    with closing(sqlite3.connect(store)) as after:
        assert after.execute("SELECT name FROM sqlite_master ORDER BY name").fetchall() == before


ENDLESS = (  # a read that never ends, with the five values a read is given
    "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c WHERE x < 4000000000)"
    " SELECT x, x, x, x, x, x FROM c WHERE x < 0"
    " AND ? IS NOT NULL AND ? IS NOT NULL AND ? IS NOT NULL AND ? IS NOT NULL AND ? IS NOT NULL"
)


def test_a_store_read_past_its_deadline_raises_storewait_naming_the_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, days = tmp_path / bars.LIVE, _days(3)
    with bars.writing(store) as round_:
        round_.daily(US, days)
    with monkeypatch.context() as planted:  # the tiny deadline is for the stuck read alone
        planted.setattr(bars_read, "READ_SECONDS", 0.2)
        began = timeit.default_timer()
        with pytest.raises(bars.StoreWait, match=rf"daily bars for {US.symbol} on {US.venue}"):
            bars.daily(store, US, what=ENDLESS)
        assert timeit.default_timer() - began < 0.4
    assert bars.daily(store, US) == days  # a quick read returns its rows unchanged


def test_the_deadline_test_passes_with_its_quick_read_slowed_by_a_second(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = bars_read.within

    def slowed(seconds: float, told: str, work: Callable[[list[sqlite3.Connection]], Any]) -> Any:
        def late(held: list[sqlite3.Connection]) -> Any:
            answer = work(held)  # a stuck read never gets here and is interrupted as before
            threading.Event().wait(1.0)  # a slow machine: the answer comes a second late
            return answer

        return real(seconds, told, late)

    monkeypatch.setattr(bars_read, "within", slowed)
    try:
        test_a_store_read_past_its_deadline_raises_storewait_naming_the_line(tmp_path, monkeypatch)
    except bars.StoreWait as held:
        told = f"the quick read was held to the stuck read's planted deadline: {held}"
        raise AssertionError(told) from None


def test_a_read_blocked_before_its_first_step_ends_within_its_limit_and_names_its_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, days = tmp_path / bars.LIVE, _days(3)
    with bars.writing(store) as round_:
        round_.daily(US, days)
    release, resumed, opener = threading.Event(), threading.Event(), bars.opened
    stalled: list[bool] = []

    def stalling(file: Path, reader: bool = False) -> sqlite3.Connection:
        if not stalled:  # only the first reader is blocked, before any step is taken
            stalled.append(True)
            release.wait(10)
        one = opener(file, reader)
        resumed.set()
        return one

    monkeypatch.setattr(bars, "opened", stalling)
    monkeypatch.setattr(bars_read, "READ_SECONDS", 0.2)
    began = timeit.default_timer()
    with pytest.raises(bars.StoreWait, match=rf"{bars.HISTORY}.*{US.symbol} on {US.venue}"):
        bars.daily(store, US)
    assert timeit.default_timer() - began < 0.5
    assert bars.daily(store, US) == days  # a second reader is served meanwhile
    release.set()
    assert resumed.wait(5)  # the blocked reader ends once let go


def test_a_job_whose_store_read_ran_out_its_limit_ends_at_once_never_held_by_the_stuck_read() -> (
    None
):
    job = (
        "import time\n"
        "from desk import bars, bars_read\n"
        "try:\n"
        "    bars_read.within(0.2, 'a read', lambda held: time.sleep(30))\n"
        "except bars.StoreWait:\n"
        "    pass\n"
    )
    began = timeit.default_timer()
    done = subprocess.run([sys.executable, "-c", job], check=False, timeout=25)  # noqa: S603 - fixed argv
    assert done.returncode == 0
    assert timeit.default_timer() - began < 10  # the stuck read's 30 s never holds the exit


def test_a_line_never_held_is_refused_to_its_caller_and_nothing_is_printed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = tmp_path / bars.LIVE
    with bars.writing(store) as round_:
        round_.daily(US, _days(2))
    printed: list[object] = []
    monkeypatch.setattr(threading, "excepthook", printed.append)
    with pytest.raises(LookupError, match=f"daily bars for {UK.symbol} on {UK.venue}"):
        bars.daily(store, UK)
    with pytest.raises(ValueError, match="odd"):  # any fault, listed or not, reaches the caller
        bars_read.within(5, "a read", lambda held: int("odd") + len(held))
    for worker in threading.enumerate():
        if worker is not threading.main_thread():
            worker.join(5)
    assert not printed  # the thread hands the fault over and ends: no traceback is its last word


def test_every_ending_of_a_time_limited_store_read_reaches_its_caller_once_with_nothing_printed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    printed: list[object] = []
    monkeypatch.setattr(threading, "excepthook", printed.append)
    release = threading.Event()

    def after_limit(held: list[sqlite3.Connection]) -> int:
        held.append(sqlite3.connect(":memory:", check_same_thread=False))
        release.wait(5)
        raise OSError("late")  # a read that fails after its caller was told: never printed

    ends: list[object] = []
    for work in (
        lambda _held: 7,
        lambda _held: int("odd"),
        after_limit,
        lambda _held: release.wait(5),
    ):
        try:
            ends.append(bars_read.within(0.2, "a read", work))
        except (ValueError, bars.StoreWait) as ending:
            ends.append(type(ending))
    release.set()
    for worker in threading.enumerate():
        if worker is not threading.main_thread():
            worker.join(5)
    assert ends == [7, ValueError, bars.StoreWait, bars.StoreWait]  # each reached its caller once
    job = (
        "import time\nfrom desk import bars_read as r\nr.within(0.2, 'a', lambda h: time.sleep(9))"
    )
    argv = [sys.executable, "-c", job]
    done = subprocess.run(argv, capture_output=True, check=False, timeout=25)  # noqa: S603 - fixed
    assert done.returncode == 1 and b"StoreWait" in done.stderr  # its one raise, the exit not held
    assert done.stderr.count(b"Traceback") == 1


def test_two_writers_taking_turns_on_one_store_each_find_the_note_naming_the_round_that_holds_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(bars, "WAIT", 0.05)  #: the note is asked, not the desk's patience
    store = tmp_path / bars.LIVE
    seen: list[str] = []
    for pid, source in ((1, Source.ARCHIVE), (2, Source.IBKR), (3, Source.ARCHIVE)):
        monkeypatch.setattr(os, "getpid", lambda pid=pid: pid)
        with bars.writing(store, source) as round_:
            round_.five(US, _fives(2))
            seen.append(bars.holder(bars.files(store)[bars.FIVE]))
            with (  # a refused try beside it leaves the holder's note as it was
                pytest.raises(bars.NoRound, match=rf"pid {pid} job"),
                bars.writing(store, Source.IBKR) as second,
            ):
                second.five(US, _fives(2))
            assert bars.holder(bars.files(store)[bars.FIVE]) == seen[-1]
        assert not list(tmp_path.glob("*.holder"))
    assert [s.split()[1] for s in seen] == ["1", "2", "3"]


def test_a_store_or_a_line_never_written_is_refused_not_read_as_empty(tmp_path: Path) -> None:
    store = tmp_path / "bars.db"
    with pytest.raises(FileNotFoundError, match="market_history.db"):
        bars.daily(store, US)
    assert not store.exists()
    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.daily(US, ())
        round_.five(UK, ())
    assert (bars.daily(store, US), bars.five(store, UK, NOON, NEXT)) == ((), ())
    for other in (UK, Line("BB", "US", "USD", 1)):
        with pytest.raises(LookupError, match=f"daily bars for {other.symbol} on {other.venue}"):
            bars.daily(store, other)
    for since, until in ((NOON.replace(tzinfo=None), NEXT), (NOON, NEXT.astimezone(ELSEWHERE))):
        with pytest.raises(ValueError, match="UTC"):
            bars.five(store, US, since, until)


def test_a_five_minute_bar_starts_on_a_five_minute_mark_in_utc() -> None:
    late = (NOON + timedelta(minutes=1), NOON + timedelta(seconds=1), NOON + TICK)
    for start in (NOON.replace(tzinfo=None), NOON.astimezone(ELSEWHERE), *late):
        with pytest.raises(ValueError, match="UTC"):
            Five(start, *ODD, 1)


def _fastest(job: Callable[[], object]) -> float:
    """The seconds the fastest of five runs took: the store's speed, not a busy machine's."""
    return min(timeit.repeat(job, number=1, repeat=5))


def test_the_deep_store_meets_its_three_benchmarks(tmp_path: Path) -> None:
    """Each of the twenty lines holds 7,000 daily bars, the sessions of 27 years, and 26,010
    five-minute bars, a year of London's sessions: the week is read hot from on top of every
    older bar, archived beneath it in the one file."""
    store, days, fives = tmp_path / "bars.db", _days(7_000), _fives(26_010)
    with bars.writing(store, Source.ARCHIVE) as round_:
        for line in LINES:
            round_.daily(line, days)
            round_.five(line, fives)
    newest = [Five(NOON + timedelta(minutes=5 * n), *ODD, 1) for n in range(1, 6)]
    rounds = iter(newest)

    def a_round() -> None:
        bar = next(rounds)
        with bars.writing(store, Source.ARCHIVE) as round_:
            for line in LINES:
                round_.five(line, (bar,))

    def a_week() -> tuple[Five, ...]:
        return bars.five(store, LINES[7], NOON - timedelta(7), NEXT)

    round_took = _fastest(a_round)
    assert round_took < ROUND, f"a round of {len(LINES)} lines took {round_took:.3f}s"
    assert bars.five(store, LINES[19], NEXT, NEXT + timedelta(hours=1)) == tuple(newest)
    assert a_week() == fives[-511:]
    week_took = _fastest(a_week)
    assert week_took < WEEK, f"a week took {week_took:.3f}s"
    assert bars.daily(store, LINES[7]) == days
    history_took = _fastest(lambda: bars.daily(store, LINES[7]))
    assert history_took < HISTORY, f"a history took {history_took:.3f}s"


def _at(minutes: int, *prices: str, volume: int = 5, noon: datetime = NOON) -> Five:
    """A bar so many minutes after noon: its open, high, low and close, or 10, 11, 9 and 10."""
    open_, high, low, close = (*prices, *("10", "11", "9", "10")[len(prices) :])
    start = noon + timedelta(minutes=minutes)
    return Five(start, Decimal(open_), Decimal(high), Decimal(low), Decimal(close), volume)


def test_a_five_minute_bar_enters_through_the_checks_the_daily_store_makes() -> None:
    eve = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)  #: a half-day: London shuts at 12:30
    line = replace(UK, suspended=frozenset({date(2026, 11, 12)}))
    stretched = replace(_at(5), open=Decimal("11.2"), high=Decimal("11.2"), low=Decimal("8.8"))
    stretched = replace(stretched, close=Decimal("8.8"))
    good = [_at(-240), _at(0), stretched, _at(40), _at(265), _at(25, noon=eve)]
    hours, price = "is outside the trading hours of the LSE calendar", "has a price or volume that"
    odd = {
        _at(-245): f"2026-11-13 07:55 {hours}",
        _at(270): f"2026-11-13 16:30 {hours}",
        _at(0, noon=NOON + timedelta(1)): f"2026-11-14 12:00 {hours}",
        _at(30, noon=eve): f"2026-12-24 12:30 {hours}",
        _at(0, noon=NOON - timedelta(1)): "2026-11-12 12:00 has a bar, yet BA records the day"
        " as suspended",
        _at(0, noon=NOON.replace(year=2030)): f"2030-11-13 12:00 {hours}",  # no calendar yet
        _at(10, "Infinity"): f"2026-11-13 12:10 {price} cannot be",
        _at(15, "10", "11", "0"): f"2026-11-13 12:15 {price} cannot be",
        _at(20, volume=-1): f"2026-11-13 12:20 {price} cannot be",
        _at(25, "11.4"): "2026-11-13 12:25 has an open or close outside its high and low",
        _at(30, "10", "8"): "2026-11-13 12:30 has an open or close outside its high and low",
        _at(45, "10.05", "10", "10.1", "10.05"): "2026-11-13 12:45 has an open or close outside"
        " its high and low",
    }
    given = [*odd, _at(35), _at(35, volume=6), _at(40), *good]
    given[given.index(stretched)] = _at(5, "11.2", "11", "9", "8.8")
    kept, faults = bars.checked(line, given[::-1])
    assert kept == good
    assert faults == sorted([*odd.values(), "2026-11-13 12:35 given 2 ways; none kept"])


def test_a_one_minute_bar_meets_the_same_checks_as_a_five_minute_one() -> None:
    one = [
        Timed(
            "1m", NOON + timedelta(minutes=m), Decimal(10), Decimal(11), Decimal(9), Decimal(10), 5
        )
        for m in (0, 1)
    ]
    wrong = replace(one[1], high=Decimal(8))
    kept, faults = bars.checked(LINES[0], [*one[:1], wrong])
    assert (kept, len(faults)) == (one[:1], 1)
    assert bars.checked(LINES[0], one) == (one, [])


def test_a_wrong_unit_is_not_kept_and_any_other_far_move_is_kept_as_a_fault() -> None:
    pence, tenth, double = ("1000", "1100", "900", "1000"), ("0.1",) * 4, ("20", "22", "18", "20")
    given = [_at(0, *pence), _at(5), _at(10), _at(15, *pence), _at(20), _at(25)]
    given += [_at(30, *double), _at(35, *pence), _at(40, *tenth), _at(45)]
    #: a spike, out of line with the bar before and the bar after; then a move of exactly JUMP
    given += [_at(50, "10", "30"), _at(55, "10", "11", "10"), _at(60, "16", "16", "10", "16")]
    kept, faults = bars.checked(UK, given)
    assert kept == [given[n] for n in (1, 2, 4, 5, 6, 9, 10, 11, 12)]
    unit = "is a hundredfold from the bars around it: a wrong unit"
    assert faults == [
        *(f"2026-11-13 12:{minute} {unit}" for minute in ("00", "15")),
        "2026-11-13 12:30 moved from 10 to 20",
        *(f"2026-11-13 12:{minute} {unit}" for minute in ("35", "40")),
        "2026-11-13 12:45 moved from 20 to 10",
        "2026-11-13 12:50 moved from 10 to 10",
        "2026-11-13 12:55 moved from 10 to 10",
    ]
    assert bars.checked(UK, [_at(0, *pence)]) == ([_at(0, *pence)], [])  # nothing to judge it by


def test_each_evenings_bars_are_kept_in_one_round_and_none_is_ever_thrown_away(
    tmp_path: Path,
) -> None:
    store, first, late = tmp_path / "bars.db", [_at(n) for n in range(0, 50, 5)], _at(180)
    gone = "the archive refused it: URLError: gone"
    assert bars.keep(store, {UK: first, US: Refused("URLError: gone")}) == {UK: (), US: (gone,)}
    restated, bad = replace(first[9], volume=99), replace(first[0], low=Decimal(0))
    evening = {UK: iter([restated, _at(50), bad, _at(270)]), US: [late, _at(0)]}
    assert bars.keep(store, evening) == {
        UK: (
            "2026-11-13 12:00 has a price or volume that cannot be",
            "2026-11-13 16:30 is outside the trading hours of the LSE calendar",
        ),
        US: ("2026-11-13 12:00 is outside the trading hours of the US calendar",),
    }
    held = (*first[:9], restated, _at(50))

    def cut() -> Iterator[Five]:
        yield _at(185)
        raise OSError("the answer was cut short")

    with pytest.raises(OSError, match="cut short"):
        bars.keep(store, {UK: [_at(55)], US: cut()})
    assert bars.keep(store, {UK: Refused("URLError: gone"), US: ()}) == {UK: (gone,), US: ()}
    pence = [_at(n, "1000", "1100", "900", "1000") for n in (0, 5, 55)]  # the whole answer
    unit = "is a hundredfold from the bars around it: a wrong unit"
    assert bars.keep(store, {UK: pence}) == {
        UK: tuple(f"2026-11-13 12:{minute} {unit}" for minute in ("00", "05", "55"))
    }
    assert bars.five(store, UK, bars.EPOCH, NEXT + timedelta(1)) == held
    assert bars.five(store, US, bars.EPOCH, NEXT + timedelta(1)) == (late,)


def test_the_audit_rechecks_every_held_line_and_names_its_faults(tmp_path: Path) -> None:
    store, ten = tmp_path / "bars.db", Decimal(10)
    good = [Bar(date(2026, 11, 2) + timedelta(n), ten, ten + 1, ten - 1, ten, 5) for n in range(5)]
    bad = replace(good[2], high=Decimal(1), low=Decimal(2))  # a high below its low
    stray = Five(datetime(2026, 11, 14, 12, 0, tzinfo=UTC), ten, ten, ten, ten, 1)
    with bars.writing(store) as round_:
        round_.daily(Line("ZZZ", "US", "USD", 1), [*good[:2], bad, *good[3:]])  # a research ticker
        round_.daily(US, good)
        round_.five(US, [stray])  # a Saturday: outside the venue's hours
    before = store.stat().st_mtime_ns
    said = audit.audit(store)
    assert said.startswith("bars audit: 3 lines, 11 bars, 3 faults (")
    assert "worst: ZZZ on US (daily) 2, BA on US (five-minute) 1" in said
    assert store.stat().st_mtime_ns == before


def test_the_prices_reads_have_a_home_of_their_own_and_the_writer_only_writes() -> None:
    writer = Path(bars.__file__)
    own = {
        n.name for n in ast.parse(writer.read_text("utf-8")).body if isinstance(n, ast.FunctionDef)
    }
    reads = {"within", "bridge", "daily", "five", "timed", "oldest", "newest", "sources"}
    assert not own & reads and "_read" in vars(bars_read.Reads)  # no read left in the writer's file
    assert all(getattr(bars, n).__self__ is bars._reads for n in ("daily", "five", "newest"))
    assert len(writer.read_text("utf-8").splitlines()) <= 574 * 2 // 3  # a third shorter than 574


def test_a_lower_ranked_feed_never_takes_the_place_of_the_brokers_bar(tmp_path: Path) -> None:
    """His ruling: the broker first for every bar, the free archive fills gaps only."""
    line = Line("BA", "LSE", "GBP", 1)
    noon = datetime(2026, 11, 13, 12, 0, tzinfo=UTC)
    later = noon + timedelta(minutes=5)
    store = tmp_path / bars.LIVE

    def bar(at: datetime, price: str) -> Five:
        value = Decimal(price)
        return Five(at, value, value, value, value, 10)

    def closes() -> list[Decimal]:
        return [b.close for b in bars.five(store, line, bars.EPOCH, noon + timedelta(days=1))]

    bars.keep(store, {line: [bar(noon, "600")]}, Source.IBKR)
    bars.keep(store, {line: [bar(noon, "603"), bar(later, "604")]}, Source.ARCHIVE)
    assert closes() == [Decimal("600"), Decimal("604")]
    bars.keep(store, {line: [bar(later, "605")]}, Source.IBKR)
    assert closes() == [Decimal("600"), Decimal("605")]
    assert bars_schema.RANKED[:2] == (Source.IBKR, Source.ARCHIVE)


def test_a_store_whose_bar_table_has_drifted_is_refused_by_name_before_a_round_begins(
    tmp_path: Path,
) -> None:
    store = tmp_path / "bars.db"
    with bars.writing(store) as round_:
        round_.daily(LINES[0], _days(3))
    history = bars.files(store)[bars.DAILY]
    with closing(sqlite3.connect(history)) as one, one:
        one.execute("ALTER TABLE bar DROP COLUMN source")  # an old store: brought up to date
    with bars.writing(store) as round_:
        round_.daily(LINES[0], _days(4))
    with closing(sqlite3.connect(history)) as one, one:
        one.execute("ALTER TABLE bar DROP COLUMN volume")
    with pytest.raises(ValueError, match=rf"{history.name}.*volume"), bars.writing(store):
        pass


def test_the_live_read_gives_the_brokers_bars_alone_and_never_an_archive_bar(
    tmp_path: Path,
) -> None:
    store, line = tmp_path / "bars.db", LINES[0]
    start = datetime(2026, 12, 18, 15, 0, tzinfo=UTC)
    price = (Decimal("10"), Decimal("11"), Decimal("9"), Decimal("10.5"))
    broker = tuple(Five(start + timedelta(minutes=5 * n), *price, 100 + n) for n in range(3))
    planted = Five(start + timedelta(minutes=15), *price, 999)
    with bars.writing(store, Source.IBKR) as round_:
        round_.five(line, broker)
    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.five(line, (planted,))
    until = start + timedelta(hours=1)
    assert bars.five(store, line, start, until) == (*broker, planted)
    assert bars.broker_five(store, line, start, until) == broker


def test_a_daily_move_over_three_times_no_split_explains_is_refused_on_entry(
    tmp_path: Path,
) -> None:
    """Part of RB-854: a day over three times, or under a third of, both held neighbours that no
    recorded split, move or change of quote explains is named and never kept; a recorded split and
    a leveraged fund's real worst day still land."""
    line = next(ln for ln in LINES if ln.symbol == "AAPL")
    tue = date(2026, 12, 8)

    def bar(day: date, price: str) -> Bar:
        return Bar(day, *(Decimal(price),) * 4, 1000)

    with bars.writing(tmp_path / bars.LIVE, Source.IBKR) as held:
        held.days(line, [bar(tue - timedelta(1), "100"), bar(tue + timedelta(1), "100")])
    with bars.writing(tmp_path / bars.LIVE, Source.ARCHIVE) as held:
        assert held.days(line, [bar(tue, "480")]) == 0  # NVDA's 4.8 times: no market made it
        assert any(str(tue) in told for told in held.astray)
        assert held.days(line, [bar(tue, "45")]) == 0  # not geared: under half (RB-523)
        geared = replace(line, leverage=3)
        assert held.days(geared, [bar(tue, "45")]) == 1  # a 3x fund's worst day, down 55%
    split = replace(line, splits=frozenset({(tue, Decimal(10))}))
    with bars.writing(tmp_path / "split.db", Source.IBKR) as held:
        held.days(split, [bar(tue - timedelta(1), "1000"), bar(tue + timedelta(1), "1000")])
        assert held.days(split, [bar(tue, "100")]) == 1  # a recorded split is not judged


def test_a_free_sources_five_minute_price_far_off_the_held_ones_is_refused_and_named(
    tmp_path: Path,
) -> None:
    """RB-703: a planted split and jump are each refused at the one door, the broker's not."""
    spy = next(line for line in LINES if line.symbol == "SPY")
    store, first = tmp_path / bars.LIVE, datetime(2026, 11, 16, 14, 30, tzinfo=UTC)

    def five(n: int, price: int) -> Five:
        return Five(first + n * timedelta(minutes=5), *(Decimal(price),) * 4, 1000)

    bars.keep(store, {spy: [five(0, 600), five(1, 601)]}, Source.IBKR)
    said = bars.keep(store, {spy: [five(0, 600), five(2, 3000), five(3, 120), five(4, 602)]})
    held = bars.five(store, spy, first, first + timedelta(hours=1))
    assert [bar.close for bar in held] == [600, 601, 602]
    assert [why.split()[4] for why in said[spy] if "not kept" in why] == ["14:40", "14:45"]
    assert not any("differ" in why for why in said[spy])  # a refused bar gave way to nothing
    assert bars.keep(store, {spy: [five(5, 3000)]}, Source.IBKR)[spy] == ()  # as before
    split = replace(spy, splits=frozenset({(first.date(), Decimal(5))}))
    assert bars.keep(store, {split: [five(6, 120)]})[split] == ()  # on record: not judged
    fresh = tmp_path / "fresh" / bars.LIVE  # an empty day: the bad bar comes first
    with bars.writing(fresh, Source.IBKR) as round_:
        round_.days(spy, [Bar(first.date() - timedelta(3), *(Decimal(600),) * 4, 1000)])
    assert "not kept" in bars.keep(fresh, {spy: [five(0, 3000)]})[spy][0]
    assert bars.keep(fresh, {spy: [five(1, 600)]})[spy] == ()
    bare = tmp_path / "bare" / bars.LIVE  # no close to judge by: nothing locks the day
    bars.keep(bare, {spy: [five(0, 3000)]})
    bars.keep(bare, {spy: [five(1, 600)]})
    assert len(bars.five(bare, spy, first, first + timedelta(hours=1))) == 2
