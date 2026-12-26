"""A pass of many reads holds one connection to each database and never an old answer (RB-822)."""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import threading
import timeit
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, bars_read
from desk.lines import LINES
from desk.store import Bar

LINE, OTHER = LINES[0], LINES[1]


def _days(n: int, price: int = 10) -> tuple[Bar, ...]:
    at = Decimal(price)
    return tuple(Bar(date(2026, 1, 5) + timedelta(i), at, at, at, at, 5) for i in range(n))


def _store(folder: Path, n: int, price: int = 10) -> Path:
    folder.mkdir(exist_ok=True)
    live = folder / bars.LIVE
    with bars.writing(live) as round_:
        round_.daily(LINE, _days(n, price))
    return live


def _counted(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    opens: list[Path] = []
    opener = bars.opened

    def counting(file: Path, reader: bool = False) -> sqlite3.Connection:
        if reader:
            opens.append(file)
        return opener(file, reader)

    monkeypatch.setattr(bars, "opened", counting)
    return opens


def test_a_pass_opens_each_database_once_and_closes_it_on_the_way_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, opens = _store(tmp_path, 3), _counted(monkeypatch)
    for _ in range(20):
        assert bars.daily(store, LINE) == _days(3)
    assert len(opens) == 20  # outside a pass, a connection a read, as before
    opens.clear()
    before = set(threading.enumerate())
    with bars_read.one_pass(), bars_read.one_pass():  # a pass inside a pass is the same one
        for _ in range(20):
            assert bars.daily(store, LINE) == _days(3)
            with pytest.raises(LookupError, match=f"daily bars for {OTHER.symbol}"):
                bars.daily(store, OTHER)
    assert len(opens) == 1
    assert set(threading.enumerate()) <= before
    bars.files(store)[bars.DAILY].unlink()  # Windows refuses this of a file still held


WRITER = """
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from desk import bars
from desk.lines import LINES
from desk.store import Bar
at = Decimal(11)
with bars.writing(Path(sys.argv[1])) as round_:
    round_.daily(LINES[0], (Bar(date(2026, 3, 2), at, at, at, at, 7),))
"""


def test_a_write_by_another_process_between_two_reads_of_a_pass_is_seen(tmp_path: Path) -> None:
    store = _store(tmp_path, 3)
    with bars_read.one_pass():
        assert len(bars.daily(store, LINE)) == 3
        assert len(bars.daily(store, LINE)) == 3
        root = str(Path(bars.__file__).parents[1])
        subprocess.run(  # noqa: S603 - fixed argv
            [sys.executable, "-c", WRITER, str(store)],
            check=True,
            timeout=60,
            env={**os.environ, "PYTHONPATH": root},
        )
        assert [b.day for b in bars.daily(store, LINE)][3:] == [date(2026, 3, 2)]
        newest = bars.newest(store, LINE, bars.DAILY)
        assert newest is not None and newest[0] == date(2026, 3, 2).toordinal()


def test_a_store_replaced_between_two_passes_is_seen(tmp_path: Path) -> None:
    store, new = _store(tmp_path / "a", 3), _store(tmp_path / "b", 5, 20)
    with bars_read.one_pass():
        assert bars.daily(store, LINE) == _days(3)
    bars.files(new)[bars.DAILY].replace(bars.files(store)[bars.DAILY])
    with bars_read.one_pass():
        assert bars.daily(store, LINE) == _days(5, 20)


def test_a_path_that_names_another_file_inside_a_pass_is_opened_anew(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Windows refuses to replace a held file, so the replacement is played: the path's identity
    and what opening it gives both become another store's."""
    store, new = _store(tmp_path / "a", 3), _store(tmp_path / "b", 5, 20)
    opener, identity, replaced = bars.opened, bars_read._identity, threading.Event()

    def now(path: Path) -> Path:
        return bars.files(new)[bars.DAILY] if replaced.is_set() else path

    monkeypatch.setattr(bars, "opened", lambda file, reader=False: opener(now(file), reader))
    monkeypatch.setattr(bars_read, "_identity", lambda path: identity(now(path)))
    with bars_read.one_pass():
        assert bars.daily(store, LINE) == _days(3)
        replaced.set()
        assert bars.daily(store, LINE) == _days(5, 20)


def test_a_stuck_read_in_a_pass_ends_at_its_limit_and_the_next_read_is_served(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store(tmp_path, 3)
    release, stuck, opener = threading.Event(), threading.Event(), bars.opened

    def stalling(file: Path, reader: bool = False) -> sqlite3.Connection:
        if reader and stuck.is_set():
            stuck.clear()
            release.wait(10)
        return opener(file, reader)

    monkeypatch.setattr(bars, "opened", stalling)
    with bars_read.one_pass():
        assert bars.daily(store, LINE) == _days(3)
        with bars.writing(store) as round_:  # the held answer no longer stands
            round_.daily(LINE, _days(4))
        stuck.set()
        monkeypatch.setattr(bars_read, "READ_SECONDS", 0.2)
        began = timeit.default_timer()
        with pytest.raises(bars.StoreWait, match=rf"daily bars for {LINE.symbol} on {LINE.venue}"):
            bars.daily(store, LINE)
        assert 0.2 <= timeit.default_timer() - began < 0.5
        assert bars.daily(store, LINE) == _days(4)
        release.set()


def test_a_read_that_never_ends_is_interrupted_in_a_pass_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    endless = (  # the five values a read is given, and no end
        "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c WHERE x < 4000000000)"
        " SELECT x, x, x, x, x, x FROM c WHERE x < 0"
        " AND ? IS NOT NULL AND ? IS NOT NULL AND ? IS NOT NULL AND ? IS NOT NULL"
        " AND ? IS NOT NULL"
    )
    store = _store(tmp_path, 3)
    before = set(threading.enumerate())
    with bars_read.one_pass():
        assert bars.daily(store, LINE) == _days(3)
        monkeypatch.setattr(bars_read, "READ_SECONDS", 0.2)
        began = timeit.default_timer()
        with pytest.raises(bars.StoreWait, match=LINE.symbol):
            bars.daily(store, LINE, what=endless)
        assert timeit.default_timer() - began < 0.4
    for worker in set(threading.enumerate()) - before:
        worker.join(5)
        assert not worker.is_alive()  # interrupted, so the given-up thread ends


def test_a_read_a_pass_has_answered_with_nothing_committed_since_asks_the_store_one_question(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, opener = _store(tmp_path, 3), bars.opened
    said: list[str] = []

    def tracing(file: Path, reader: bool = False) -> sqlite3.Connection:
        held = opener(file, reader)
        if reader:
            held.set_trace_callback(said.append)
        return held

    monkeypatch.setattr(bars, "opened", tracing)
    with bars_read.one_pass():
        assert bars.daily(store, LINE) == _days(3)
        said.clear()
        assert bars.daily(store, LINE) == _days(3)
        assert len(said) == 1 and "data_version" in said[0], said  # no read begun for it
        with bars.writing(store) as round_:  # the held answer no longer stands
            round_.daily(LINE, _days(4))
        assert bars.daily(store, LINE) == _days(4)
        with pytest.raises(LookupError, match=f"daily bars for {OTHER.symbol}"):
            bars.daily(store, OTHER)
