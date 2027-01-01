"""The night takes the days held a hundredfold out of their unit out of what is read, by the
repair command's own step, and leaves every real large move as it is (RB-854)."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from contextlib import closing
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import bars, venues
from desk.bars import Source
from desk.lines import POLLED_LINES, Line
from desk.store import Answer, Bar
from lab import universe

NIGHT = date(2026, 11, 13)
POUNDS = next(x for x in POLLED_LINES if x.currency == "GBP" and x.leverage == 1 and not x.splits)
DOLLARS = universe.SP500[0]


def _hold(data: Path, line: Line, moved: dict[int, str]) -> list[date]:
    """Forty sessions of the line at 3.50, then the closes in `moved` set as the store holds them
    from before its checks; the days."""
    days = list(venues.sessions(line.venue, date(2026, 9, 1), date(2026, 11, 2)))[:40]
    sound = Decimal("3.5")
    with bars.writing(data / bars.LIVE, Source.IBKR) as held:
        held.daily(line, [Bar(day, sound, sound, sound, sound, 1000) for day in days])
    with closing(sqlite3.connect(data / bars.HISTORY)) as raw:
        for at, close in moved.items():
            raw.execute(
                "UPDATE bar SET open = ?, high = ?, low = ?, close = ?"
                " WHERE symbol = ? AND span = 'daily' AND at = ?",
                (close, close, close, close, line.symbol, days[at].toordinal()),
            )
        raw.commit()
    return days


def _broker(lines: Sequence[Line], _day: date) -> dict[Line, Answer]:
    return {line: () for line in lines}


def test_the_night_withdraws_a_hundredfold_there_and_back_and_keeps_every_real_move(
    tmp_path: Path,
) -> None:
    pence = {5: "350", 6: "352", 7: "351"}  # pence kept as pounds, there and back
    crash = {15: "14", 16: "14.2"}  # two days at four times the price: real, or for a person
    step = dict.fromkeys(range(30, 40), "350")  # a hundredfold that stays: a consolidation
    days = _hold(tmp_path, POUNDS, {**pence, **crash, **step})
    theirs = _hold(tmp_path, DOLLARS, {20: "14"})  # a dollar line's one wild day

    said = universe.nightly(tmp_path, NIGHT, (DOLLARS,), lambda *_: (), broker=_broker)

    read = [bar.day for bar in bars.daily(tmp_path / bars.LIVE, POUNDS)]
    assert read == [*days[:5], *days[8:]], "the night left days in pence to be read"
    assert [bar.day for bar in bars.daily(tmp_path / bars.LIVE, DOLLARS)] == theirs
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as raw:
        asked = "SELECT close FROM bar WHERE symbol = ? AND span = 'daily' AND at = ?"
        rows = [raw.execute(asked, (POUNDS.symbol, days[n].toordinal())).fetchone() for n in pence]
    assert rows == [("350",), ("352",), ("351",)], "a withdrawn day's row is kept as it was"
    assert "3 days a hundredfold" in said and "5 moves over three times on 2 lines" in said

    again = universe.nightly(tmp_path, NIGHT, (DOLLARS,), lambda *_: (), broker=_broker)
    assert [bar.day for bar in bars.daily(tmp_path / bars.LIVE, POUNDS)] == read
    assert "0 days a hundredfold" in again
