"""A day about double, or half, both its neighbours is withdrawn from what is read (RB-854)."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from contextlib import closing
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import audit, bars, lines, store_repair
from desk.bars import Source
from desk.lines import POLLED_LINES, Line
from desk.store import Bar

LINE = next(x for x in POLLED_LINES if x.currency == "USD" and x.leverage == 1)
DAYS = [date(2026, 12, 7) + timedelta(n) for n in range(5)]


def _store(home: Path, closes: str) -> Path:
    path = home / bars.LIVE
    path.parent.mkdir(parents=True)
    sound = Decimal(12)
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


def _unasked(_line: Line, _first: date, _last: date) -> Sequence[Bar]:
    raise AssertionError("a withdrawal asks no price source")


def _withdraw(path: Path, *write: str) -> int:
    argv = [LINE.symbol, str(DAYS[2]), str(DAYS[2]), "WITHDRAW", *write]
    return store_repair.main(path, argv, _unasked)


def _read(path: Path) -> list[date]:
    return [bar.day for bar in bars.daily(path, LINE)]


def _named(path: Path) -> list[str]:
    return audit._audited(path, LINE.venue, LINE.symbol, bars.DAILY)[1]


def test_a_day_about_double_both_its_neighbours_is_withdrawn_from_what_is_read(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    for name, closes in (("up", "12 12.04 25.92 12.02 12"), ("down", "12 12.04 5.9 12.02 12")):
        path = _store(tmp_path / name, closes)
        assert any(str(DAYS[2]) in what for what in _named(path))
        assert _withdraw(path) == 0
        assert str(DAYS[2]) in capsys.readouterr().out
        assert _read(path) == DAYS
        assert _withdraw(path, "WRITE") == 0
        assert _read(path) == [*DAYS[:2], *DAYS[3:]]
    stays = (("clean", "12 12.04 12.1 12.02 12"), ("half", "12 12.04 18 12.02 12"))
    for name, closes in (*stays, ("apart", "12 12 40 18 18")):  # its sides disagree
        path = _store(tmp_path / name, closes)
        assert _withdraw(path, "WRITE") == 1
        assert _read(path) == DAYS
    assert _named(tmp_path / "clean" / bars.LIVE) == []
    moved = frozenset({(DAYS[2], Decimal("25.92")), (DAYS[3], Decimal("12.02"))})
    known = replace(LINE, real_moves=moved)
    plain = lines.held
    for module in (lines, store_repair):
        monkeypatch.setattr(module, "held", lambda v, s: known if v == LINE.venue else plain(v, s))
    path = _store(tmp_path / "recorded", "12 12.04 25.92 12.02 12")
    assert _named(path) == []
    capsys.readouterr()
    assert _withdraw(path, "WRITE") == 1
    assert "nothing withdrawn" in capsys.readouterr().err
    assert _read(path) == DAYS
