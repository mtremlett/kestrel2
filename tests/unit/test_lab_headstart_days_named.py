"""The old-row replacer told a line's name (RB-1281): told first, then written, from the line's own
first old day; an old day no free source gives is taken out of what is read, its row kept."""

from __future__ import annotations

import runpy
import sqlite3
import sys
from contextlib import closing
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import archive, bars
from desk.bars import Source
from desk.lines import Line
from desk.store import Bar

XLK, UUP, DBB = (Line(name, "US", "USD", 1) for name in ("XLK", "UUP", "DBB"))
TURN = [date(1999, 12, 30), date(1999, 12, 31), date(2000, 1, 3)]
MARCH = [date(2007, 2, 27), date(2007, 2, 28), date(2007, 3, 1), date(2007, 3, 2), date(2007, 3, 5)]


def _bar(day: date, close: str) -> Bar:
    """A day of one price."""
    price = Decimal(close)
    return Bar(day, price, price, price, price, 100)


#: What the free archive gives: as traded, UUP from 1 March 2007 alone.
GIVEN = {
    "XLK": [_bar(d, c) for d, c in zip(TURN, ("27.03", "26.94", "27.72"), strict=True)],
    "UUP": [_bar(d, c) for d, c in zip(MARCH[2:], ("24.97", "24.96", "25.12"), strict=True)],
    "DBB": [_bar(MARCH[3], "24.00")],
}


def _store(home: Path) -> Path:
    """The funds as held: XLK and UUP with the old desk's days, dividends out, beside true days as
    traded; DBB with old days at the very price the archive gives."""
    path = home / bars.LIVE
    with bars.writing(path, Source.ARCHIVE) as true:
        true.daily(XLK, [_bar(TURN[2], "27.72")])
        true.daily(UUP, [_bar(MARCH[3], "24.96")])
    with bars.writing(path, Source.DATABASE) as old:
        old.days(XLK, [_bar(TURN[0], "20.09"), _bar(TURN[1], "20.02")])
        old.days(DBB, [_bar(d, "24.00") for d in MARCH[2:4]])
        old.days(UUP, [_bar(d, "22.20") for d in MARCH if d != MARCH[3]])
    return path


def _closes(path: Path, line: Line) -> list[str]:
    return [f"{b.close:.2f}" for b in sorted(bars.daily(path, line), key=lambda b: b.day)]


COUNTS = {
    "bar": "SELECT count(*) FROM bar",
    "correction": "SELECT count(*) FROM correction",
}


def _rows(path: Path, table: str) -> int:
    with closing(sqlite3.connect(bars.files(path)[bars.DAILY])) as one:
        return int(one.execute(COUNTS[table]).fetchone()[0])


def test_named_lines_old_days_are_told_then_replaced_and_a_day_no_source_gives_is_not_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fetch(line: Line, day: date, *_: object, since: date = TURN[2]) -> tuple[Bar, ...]:
        return tuple(b for b in GIVEN[line.symbol] if since <= b.day < day)

    def said(*words: str) -> str:
        """The program run as a person runs it, ending green."""
        monkeypatch.setattr(sys, "argv", ["headstart_days", "old", *words])
        with pytest.raises(SystemExit) as end:
            runpy.run_module("lab.headstart_days", run_name="__main__")
        assert end.value.code == 0, end.value.code
        return capsys.readouterr().out

    monkeypatch.setattr(archive, "fetch", fetch)
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))
    path = _store(tmp_path)
    rows, before = _rows(path, "bar"), [_closes(path, x) for x in (XLK, UUP, DBB)]

    told = said("XLK", "UUP", "DBB")
    assert "XLK: would replace 2, would withdraw 0" in told, told
    assert "UUP: would replace 2, would withdraw 2: 2007-02-27 2007-02-28" in told, told
    assert "DBB: would replace 1, would withdraw 0" in told and "2007-03-01 stands" in told, told
    assert [_closes(path, x) for x in (XLK, UUP, DBB)] == before, "told alone, nothing is written"

    told = said("XLK", "UUP", "DBB", "WRITE")
    assert "XLK: replaced 2, withdrew 0" in told and "UUP: replaced 2, withdrew 2" in told, told
    assert _closes(path, XLK) == ["27.03", "26.94", "27.72"]
    assert _closes(path, UUP) == ["24.97", "24.96", "25.12"], "the two days nobody gives are unread"
    assert _closes(path, DBB) == ["24.00", "24.00"], "a lone day at the archive's own prices stays"
    assert _rows(path, "bar") == rows and _rows(path, "correction") == 4, "every old row is kept"
    assert "UUP: replaced 0, withdrew 0" in said("UUP", "WRITE"), "a second run changes nothing"


def test_an_unknown_name_or_refused_archive_ends_red_and_writes_nothing_and_none_is_not_told(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def run(*words: str) -> object:
        """The program run as a person runs it: the exit it ends with (0 when green)."""
        monkeypatch.setattr(sys, "argv", ["headstart_days", "old", *words])
        with pytest.raises(SystemExit) as end:
            runpy.run_module("lab.headstart_days", run_name="__main__")
        return end.value.code

    def refused(line: Line, *_: object, **__: object) -> tuple[Bar, ...]:
        raise OSError(f"the archive refused {line.symbol}")

    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))
    path = _store(tmp_path)
    before = [_closes(path, x) for x in (XLK, UUP, DBB)]
    monkeypatch.setattr(archive, "fetch", refused)
    assert isinstance(run("XLK", "WRITE"), str) and isinstance(run("NOPE", "WRITE"), str)
    assert [_closes(path, x) for x in (XLK, UUP, DBB)] == before, "a refused answer writes nothing"
    monkeypatch.setattr(archive, "fetch", lambda *_, **__: ())
    assert run("XLK") == 0
    told = capsys.readouterr().out
    assert "XLK: would replace 0, would withdraw 0" in told, told
    assert told.count("could not be told") == 2, "two old days with nothing to judge them by"
