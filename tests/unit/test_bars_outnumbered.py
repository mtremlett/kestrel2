"""Dollar days held first give way to the true pound days that outnumber them (RB-919)."""

from __future__ import annotations

import sqlite3
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars
from desk.bars_outnumbered import outnumbered
from desk.lines import LINES, POUND
from desk.spans import DAILY
from desk.store import Bar

FUND = next(line for line in LINES if line.symbol == "IITU")
DAYS = [date(2026, 12, 7) + timedelta(n) for n in (0, 1, 2, 3, 4, 7, 8, 9, 10, 11)]


def _bars(days: list[date], close: str) -> list[Bar]:
    return [Bar(d, *(Decimal(close),) * 4, 1000) for d in days]


def _written(
    live: Path, source: bars.Source, given: int, old: str = "150", new: str = "100"
) -> None:
    """Three days held at `old` (dollars) from `source`, then `given` at `new` (pounds)."""
    with bars.writing(live, bars.Source.IBKR) as round_:
        round_.days(POUND, _bars(DAYS, "1.5"))
    with bars.writing(live, source) as round_:
        round_.days(FUND, _bars(DAYS[:3], old))
    with bars.writing(live, bars.Source.ARCHIVE) as round_:
        round_.days(FUND, _bars(DAYS[3 : 3 + given], new))


def test_bars_outnumbered_dollar_days_give_way_to_pound_days(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Seven pound days outnumber three held dollar days: the pound days are kept, the dollar
    days withdrawn, named and still stored. Two pound days, or the broker's own held days,
    change nothing, nor does a longer dollar write over held pound days."""
    live = tmp_path / "more" / bars.LIVE
    _written(live, bars.Source.ARCHIVE, 7)

    assert [b.day for b in bars.daily(live, FUND)] == DAYS[3:]
    told = capsys.readouterr().err.splitlines()
    for day in DAYS[:3]:
        assert any("IITU" in x and str(day) in x and "pound" in x for x in told), told
    with bars.writing(live, bars.Source.ARCHIVE) as round_:
        assert sorted(round_.held(FUND, DAYS[0], DAYS[-1])) == DAYS

    for name, source, given in (
        ("fewer", bars.Source.ARCHIVE, 2),
        ("tie", bars.Source.ARCHIVE, 3),
        ("broker", bars.Source.IBKR, 7),
    ):
        live = tmp_path / name / bars.LIVE
        _written(live, source, given)
        assert [b.day for b in bars.daily(live, FUND)] == DAYS[:3], name

    live = tmp_path / "reverse" / bars.LIVE
    _written(live, bars.Source.ARCHIVE, 7, old="100", new="150")
    assert [b.day for b in bars.daily(live, FUND)] == DAYS[:3]


def test_bars_outnumbered_a_recorded_split_changes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A split on record is judged as now: the seven pound days given with it withdraw nothing."""
    split = replace(FUND, splits=frozenset({(DAYS[3], Decimal(2))}))
    live = tmp_path / bars.LIVE
    with bars.writing(live, bars.Source.IBKR) as round_:
        round_.days(POUND, _bars(DAYS, "1.5"))
    with bars.writing(live, bars.Source.ARCHIVE) as round_:
        round_.days(split, _bars(DAYS[:3], "150"))
    with bars.writing(live, bars.Source.ARCHIVE) as round_:
        round_.days(split, _bars(DAYS[3:10], "100"))
    assert "withdrawn, still stored" not in capsys.readouterr().err


def test_bars_outnumbered_a_dollar_day_inside_the_write_is_withdrawn(tmp_path: Path) -> None:
    """A dollar day held between the pound days a write gives is outnumbered too: withdrawn,
    the pound days kept, nothing of the write refused for it."""
    live = tmp_path / bars.LIVE
    with bars.writing(live, bars.Source.IBKR) as round_:
        round_.days(POUND, _bars(DAYS, "1.5"))
    with bars.writing(live, bars.Source.ARCHIVE) as round_:
        round_.days(FUND, _bars(DAYS[:3], "150"))
        round_.days(FUND, _bars([DAYS[5]], "150"))
    given = DAYS[3:5] + DAYS[6:10]
    with bars.writing(live, bars.Source.ARCHIVE) as round_:
        round_.days(FUND, _bars(given, "100"))
    assert [b.day for b in bars.daily(live, FUND)] == given


def test_bars_outnumbered_a_held_split_day_changes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A dollar day on record as a split is judged as now: no held day is withdrawn for it."""
    split = replace(FUND, splits=frozenset({(DAYS[1], Decimal(2))}))
    live = tmp_path / bars.LIVE
    with bars.writing(live, bars.Source.IBKR) as round_:
        round_.days(POUND, _bars(DAYS, "1.5"))
    with bars.writing(live, bars.Source.ARCHIVE) as round_:
        round_.days(split, _bars(DAYS[:3], "150"))
    with bars.writing(live, bars.Source.ARCHIVE) as round_:
        round_.days(split, _bars(DAYS[3:10], "100"))
    assert "withdrawn, still stored" not in capsys.readouterr().err


def test_bars_outnumbered_one_day_given_never_outnumbers_two_held(tmp_path: Path) -> None:
    """Two dollar days held and three broker pound days held, then one pound day given: the one
    day outnumbers neither the two dollar days nor anything, so nothing is withdrawn."""
    live = tmp_path / bars.LIVE
    with bars.writing(live, bars.Source.IBKR) as round_:
        round_.days(POUND, _bars(DAYS, "1.5"))
    with sqlite3.connect(bars.files(live)[DAILY]) as conn:
        rows = [(d.toordinal(), "150", bars.Source.ARCHIVE.value) for d in DAYS[:2]]
        rows += [(d.toordinal(), "100", bars.Source.IBKR.value) for d in DAYS[2:5]]
        conn.executemany(
            "INSERT INTO bar (venue, symbol, span, at, open, high, low, close, volume, source)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1000, ?)",
            [(FUND.venue, FUND.symbol, DAILY, at, c, c, c, c, src) for at, c, src in rows],
        )
        got = outnumbered(
            conn,
            FUND,
            (FUND.venue, FUND.symbol, DAILY),
            bars.Source.ARCHIVE,
            [(DAYS[5].toordinal(), Decimal("100"), False)],
        )
    assert got == {}
