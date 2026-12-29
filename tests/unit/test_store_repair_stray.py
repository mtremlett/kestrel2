"""A stretch of days held in another unit is taken out of what is read, and kept (RB-854)."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from contextlib import closing
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, store_repair
from desk.bars import Source
from desk.lines import POLLED_LINES, Line
from desk.store import Bar

LINE = next(x for x in POLLED_LINES if x.currency == "USD" and x.leverage == 1)
DAYS = [date(2026, 12, 7) + timedelta(n) for n in (0, 1, 2, 3, 4, 7, 8, 9)]


def _store(home: Path, closes: str) -> Path:
    """The line's days written sound, then set to the closes as they stand in the store today."""
    path = home / bars.LIVE
    path.parent.mkdir(parents=True)
    sound = Decimal(100)
    with bars.writing(path, Source.IBKR) as held:
        held.daily(LINE, [Bar(day, sound, sound, sound, sound, 1000) for day in DAYS])
    with closing(sqlite3.connect(home / bars.HISTORY)) as raw:
        for day, close in zip(DAYS, closes.split(), strict=True):
            raw.execute(
                "UPDATE bar SET open = ?, high = ?, low = ?, close = ? WHERE symbol = ? AND at = ?",
                (close, close, close, close, LINE.symbol, day.toordinal()),
            )
        raw.commit()
    return path


def _read(path: Path) -> list[date]:
    return [b.day for b in bars.daily(path, LINE)]


def _unasked(_line: Line, _first: date, _last: date) -> Sequence[Bar]:
    raise AssertionError("withdrawing asks no price source")


def test_a_stretch_in_another_unit_is_withdrawn_and_noted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    stray = _store(tmp_path / "stray", "100 101 10 10.1 10.2 102 67 99")
    told = [LINE.symbol, str(DAYS[1]), str(DAYS[6]), "WITHDRAW"]
    assert store_repair.main(stray, told, _unasked) == 0
    out = capsys.readouterr().out
    assert f"FACTOR {LINE.symbol}: x0.100" in out
    assert all(f"{LINE.symbol} {day}" in out for day in DAYS[2:5])
    assert all(str(day) not in out for day in (DAYS[1], DAYS[5], DAYS[6]))
    assert _read(stray) == DAYS
    assert store_repair.main(stray, [*told, "WRITE"], _unasked) == 0
    assert _read(stray) == [*DAYS[:2], *DAYS[5:]]
    with closing(sqlite3.connect(tmp_path / "stray" / bars.HISTORY)) as raw:
        query = "SELECT count(*) FROM bar WHERE symbol = ?"
        assert raw.execute(query, (LINE.symbol,)).fetchone() == (len(DAYS),)
        marked = "SELECT count(*) FROM withdrawn WHERE symbol = ?"
        assert raw.execute(marked, (LINE.symbol,)).fetchone() == (3,)

    over = _store(tmp_path / "over", "100 101 1000 1010 1020 102 67 99")
    assert store_repair.main(over, told, _unasked) == 0
    assert f"FACTOR {LINE.symbol}: x9.951" in capsys.readouterr().out

    split = _store(tmp_path / "split", "100 101 10 10.1 10.2 10.3 10.4 10.5")
    told = [LINE.symbol, str(DAYS[1]), str(DAYS[7]), "WITHDRAW", "WRITE"]
    assert store_repair.main(split, told, _unasked) == 1
    assert _read(split) == DAYS

    twice = _store(tmp_path / "twice", "100 10 100 100 10 100 100 100")
    told = [LINE.symbol, str(DAYS[2]), str(DAYS[4]), "WITHDRAW", "WRITE"]
    assert store_repair.main(twice, told, _unasked) == 0
    assert _read(twice) == [*DAYS[:4], *DAYS[5:]]

    told = [LINE.symbol, str(DAYS[0]), str(DAYS[7]), "WITHDRAW", "WRITE"]
    for name, closes in (
        ("begins", "10 100 100 10 100 100 100 100"),
        ("both", "10 100 100 100 100 100 100 10"),
    ):
        doubtful = _store(tmp_path / name, closes)
        assert store_repair.main(doubtful, told, _unasked) == 1
        assert _read(doubtful) == DAYS


def test_a_lone_first_day_of_history_in_another_unit_is_withdrawn(tmp_path: Path) -> None:
    opening = _store(tmp_path / "opening", "1 100 101 99 100 102 101 100")
    told = [LINE.symbol, str(DAYS[0]), str(DAYS[7]), "WITHDRAW", "WRITE"]
    assert store_repair.main(opening, told, _unasked) == 0
    assert _read(opening) == DAYS[1:]
    later = _store(tmp_path / "later", "1 100 101 99 100 102 101 100")
    assert store_repair.main(later, [told[0], str(DAYS[1]), *told[2:]], _unasked) == 1
    assert _read(later) == DAYS  #: the opening day lies outside the stretch named


def test_a_day_once_withdrawn_is_not_read_again_by_the_repair(tmp_path: Path) -> None:
    path = _store(tmp_path / "gone", "1 100 101 99 100 102 101 100")
    told = [LINE.symbol, str(DAYS[0]), str(DAYS[7]), "WITHDRAW", "WRITE"]
    assert store_repair.main(path, told, _unasked) == 0
    assert list(store_repair._closes(path, LINE)) == DAYS[1:]
