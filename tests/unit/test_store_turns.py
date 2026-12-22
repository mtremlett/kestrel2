"""A line's newest-bar ask and its ask back to its source's depth each have their own turn."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import backfill, bars, listing, store_fill, venues
from desk.lines import NO_TAX, Line
from desk.rollup import Candle
from desk.store import Refused

NIGHT = datetime(2026, 11, 25, 22, 0, tzinfo=UTC)  # a Wednesday, New York's session ended
BEGUN = date(2026, 10, 19)  # deeper than the thirty days the free one-minute source holds
LATE = Line("AFL", "US", "USD", 1, NO_TAX)


@dataclass(frozen=True)
class Cell:
    line: Line
    span: str


@dataclass(frozen=True)
class Ask:
    cell: Cell
    frame: str
    since: date
    until: date


def _at(day: date) -> datetime:
    return datetime.combine(day, time(16), UTC)


def _put(home: Path, span: str, line: Line, days: list[date]) -> None:
    """Bars planted straight into the database that holds their span, one a day."""
    name = bars.HISTORY if span == "daily" else bars.LIVE
    with closing(sqlite3.connect(home / name)) as db:
        for day in days:
            at = day.toordinal() if span == "daily" else int(_at(day).timestamp())
            high = "130" if span == "daily" else "100"
            row = (line.venue, line.symbol, span, at, "100", high, "100", "100", 100, "IBKR paper")
            db.execute("INSERT OR REPLACE INTO bar VALUES (?,?,?,?,?,?,?,?,?,?)", row)
            db.execute("INSERT OR IGNORE INTO held VALUES (?,?,?)", row[:3])
        db.commit()


def test_a_line_asked_for_its_newest_bars_is_still_asked_back_to_its_depth_by_the_next_batch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(backfill, "bring", lambda *_a, **_k: (0, {}))
    with bars.writing(tmp_path / bars.LIVE, bars.Source.IBKR):
        pass  # both databases exist
    asked: list[date] = []

    def plan(wants: Any, at: datetime) -> list[Ask]:  # a page a day: the deep ask fills a batch
        ends = at.date() + timedelta(1)
        return [
            Ask(Cell(w.line, w.frame), w.frame, day, day + timedelta(1))
            for w in wants
            for day in (w.since + timedelta(k) for k in range((ends - w.since).days))
        ]

    def fetch(asks: list[Ask], answer: Callable[[Any, Any], None], *_: Any) -> None:
        one = Decimal(100)
        for ask in asks:
            asked.append(ask.since)
            ran = venues.sessions("US", ask.since, ask.since)
            bar = Candle(_at(ask.since), one, one, one, one, 10, "ibkr")
            answer(ask, (bar,) if ran else ())

    def read(_root: Path, _now: datetime, lines: Any) -> dict[str, Any]:
        tick = ((Decimal(0), Decimal("0.01")),)
        return {x.symbol: listing.Listing(x, "1", "NASDAQ", 1, tick) for x in lines}

    notes, key = tmp_path / "greenkeeper-store.json", (LATE.venue, LATE.symbol)
    given = store_fill.Given(
        {key: LATE},
        [{key}],
        plan,
        fetch,
        45,
        read,
        lambda _row: None,
        notes,
        lambda _line, _span: Refused("not reached"),
        lambda: 1000.0,
    )
    _put(tmp_path, "daily", LATE, list(venues.sessions("US", BEGUN, NIGHT.date())))
    _put(tmp_path, "1m", LATE, [date(2026, 11, 23), date(2026, 11, 24)])  # late, a session behind

    store_fill.fill(tmp_path, NIGHT, given, True, 180)  # a small batch: six pages of room
    assert min(asked) == date(2026, 11, 24), "the newest bars go first, and fill the batch"
    asked.clear()
    store_fill.fill(tmp_path, NIGHT, given, True, 180)

    assert asked, "the newest bars' ask used up the deeper ask's turn"
    assert min(asked) == date(2026, 10, 26), "asked back to the source's furthest day"
    asked.clear()
    store_fill.fill(tmp_path, NIGHT, given, True, 180)
    assert not asked, "what was asked back is not asked again that day"

    with closing(sqlite3.connect(tmp_path / bars.LIVE)) as db:  # fresh, begun on the due day
        due = int(datetime.combine(NIGHT.date(), time(), UTC).timestamp())
        db.execute("DELETE FROM bar WHERE span = '1m' AND at < ?", (due,))
        db.commit()
    notes.unlink()
    store_fill.fill(tmp_path, NIGHT, given, True, 180)
    assert min(asked) < NIGHT.date() - timedelta(7), "a history begun today is asked back"
