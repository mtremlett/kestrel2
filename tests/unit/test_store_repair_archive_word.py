"""Told ARCHIVE, the repair command run as a program asks the free archive, not the broker whose
days it is there to replace (RB-854: MSTR, June 2000)."""

from __future__ import annotations

import runpy
import sqlite3
import sys
from contextlib import closing
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import archive, bars, history, paper, store_repair
from desk.bars import Source
from desk.lines import Line, held
from desk.store import Bar

MSTR = held("US", "MSTR")
DAYS = [date(2000, 6, 5) + timedelta(n) for n in range(26) if n % 7 < 5]
TENTH = range(5, 13)  #: 12 to 21 June 2000: the broker's days at a tenth
LEAP = 16  #: one day both sources give at four times the days beside it


def _bar(day: date, close: str) -> Bar:
    price = Decimal(close)
    return Bar(day, price, price, price, price, 1000)


def _run(monkeypatch: pytest.MonkeyPatch, *words: str) -> int:
    monkeypatch.setattr(sys, "argv", ["store_repair", *words])
    monkeypatch.delitem(sys.modules, "desk.store_repair", raising=False)
    with pytest.raises(SystemExit) as ended:
        runpy.run_module("desk.store_repair", run_name="__main__")
    return int(ended.value.code or 0)


def test_told_archive_a_stretch_the_archive_gives_no_day_of_is_refused_not_passed_over(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only the archive's days from first to last are kept; an answer with none of them is an
    error that says so, never a stretch with nothing to put back."""
    monkeypatch.setattr(archive, "fetch", lambda *_, **__: (_bar(DAYS[LEAP], "40"),))
    with pytest.raises(ValueError, match="answered no day"):
        store_repair._free(MSTR, DAYS[5], DAYS[12])


def test_told_archive_the_program_asks_the_archive_and_puts_back_only_the_brokers_wrong_unit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    true = {day: "40" for day in DAYS} | {DAYS[LEAP]: "160"}
    brokers = {DAYS[n]: "4" for n in TENTH} | {DAYS[LEAP]: "160"}
    store = tmp_path / bars.LIVE
    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.daily(MSTR, [_bar(day, "40") for day in DAYS])
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as raw:  # held from before the checks
        for day, close in brokers.items():
            raw.execute(
                "UPDATE bar SET open = ?, high = ?, low = ?, close = ?, source = ? WHERE at = ?",
                (close, close, close, close, Source.IBKR.value, day.toordinal()),
            )
        raw.commit()
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))

    def free(line: Line, *_: object, **__: object) -> tuple[Bar, ...]:
        assert line.symbol == "MSTR"
        return tuple(_bar(day, close) for day, close in true.items())

    def broker(*_: object, **__: object) -> dict[Line, tuple[Bar, ...]]:
        return {MSTR: tuple(_bar(day, close) for day, close in brokers.items())}

    monkeypatch.setattr(archive, "fetch", free)
    monkeypatch.setattr(history, "priced", broker)
    monkeypatch.setattr(history, "gather", lambda *_, **__: ())
    monkeypatch.setattr(paper, "Door", lambda *_, **__: None)

    def read() -> dict[date, Decimal]:
        return {b.day: b.close for b in bars.daily(store, MSTR)}

    before, span = read(), (str(DAYS[5]), str(DAYS[12]))
    assert _run(monkeypatch, "MSTR", *span, "ARCHIVE") == 0, capsys.readouterr().err
    assert read() == before, "nothing is written unless told"
    assert _run(monkeypatch, "MSTR", *span, "ARCHIVE", "WRITE") == 0
    mended = {**before, **{DAYS[n]: Decimal(40) for n in TENTH}}
    assert read() == mended
    # a large move the archive gives too is no wrong unit: it stands as held
    _run(monkeypatch, "MSTR", str(DAYS[LEAP]), str(DAYS[LEAP]), "ARCHIVE", "WRITE")
    assert read() == mended
    # and the broker giving its eight days again does not undo the repair
    with bars.writing(store, Source.IBKR) as round_:
        round_.daily(MSTR, [_bar(DAYS[n], "4") for n in TENTH])
    assert read() == mended
