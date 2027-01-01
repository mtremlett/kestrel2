"""RB-854: run as a program and told ARCHIVE, the repair asks the free archive, never the broker."""

import json
import runpy
import sqlite3
import sys
import warnings
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import archive, bars, history
from desk.bars import Source
from desk.lines import LINES
from desk.store import Bar

MSTR = next(line for line in LINES if (line.symbol, line.venue) == ("MSTR", "US"))
DAYS = [date(2000, 6, 5) + timedelta(n + 2 * (n // 5)) for n in range(13)]
WRONG, REAL = range(2, 10), 11
TRUE = {day: Decimal("600" if n == REAL else "150") for n, day in enumerate(DAYS)}


def _bar(day: date, close: Decimal) -> Bar:
    return Bar(day, close, close, close, close, 1000)


def _answer() -> bytes:
    stamps = [int(datetime(d.year, d.month, d.day, 14, 30, tzinfo=UTC).timestamp()) for d in DAYS]
    prices = [float(TRUE[day]) for day in DAYS]
    quote = {field: prices for field in ("open", "high", "low", "close")}
    quote["volume"] = [1000] * len(DAYS)
    meta = {"symbol": MSTR.symbol, "dataGranularity": "1d", "currency": "USD"}
    result = {"meta": meta, "timestamp": stamps, "indicators": {"quote": [quote]}}
    return json.dumps({"chart": {"error": None, "result": [result]}}).encode()


def test_told_archive_the_program_asks_the_archive_and_puts_back_only_the_brokers_wrong_unit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    store = tmp_path / bars.LIVE
    broker_days = {DAYS[n]: Decimal("15") for n in WRONG} | {DAYS[REAL]: TRUE[DAYS[REAL]]}
    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.days(MSTR, [_bar(d, TRUE[d]) for d in DAYS if d not in broker_days])
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as raw:  # rows from before the check
        for day, close in broker_days.items():
            key = (MSTR.venue, MSTR.symbol, "daily", day.toordinal())
            row = (*key, *(f"{close:.2f}",) * 4, 1000, Source.IBKR.value)
            raw.execute("INSERT INTO bar VALUES (?,?,?,?,?,?,?,?,?,?)", row)
        raw.commit()
    asked: list[str] = []

    def priced(*_: object) -> dict[object, list[Bar]]:
        asked.append("broker")
        return {MSTR: [_bar(day, close) for day, close in sorted(broker_days.items())]}

    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))
    monkeypatch.setattr(history, "gather", lambda *_: {})
    monkeypatch.setattr(history, "priced", priced)
    monkeypatch.setattr(archive, "PACE", 0)
    monkeypatch.setattr(archive, "_once", lambda *_: _answer())

    def run(*words: str) -> object:
        span = ["MSTR", str(DAYS[2]), str(DAYS[REAL]), "ARCHIVE", *words]
        monkeypatch.setattr(sys, "argv", ["store_repair", *span])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)  # the module is already imported
            with pytest.raises(SystemExit) as ended:
                runpy.run_module("desk.store_repair", run_name="__main__")
        return ended.value.code

    def closes() -> dict[date, Decimal]:
        return {bar.day: bar.close for bar in bars.daily(store, MSTR)}

    before = closes()
    assert run() == 0
    assert closes() == before
    told = capsys.readouterr().out.splitlines()
    assert [line.split()[3] for line in told] == [f"{DAYS[n]}:" for n in WRONG]
    assert run("WRITE") == 0
    assert closes() == TRUE
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as raw:
        assert raw.execute("SELECT count(*) FROM correction").fetchone() == (len(WRONG),)
    assert asked == []
