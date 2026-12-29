"""The nightly refresh asks the broker first; the free archive fills only what it lacks."""

import sqlite3
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import bars, history, venues
from desk.lines import Line
from desk.store import Answer, Bar, Refused
from lab import universe

DAY = date(2026, 11, 13)
HELD, UNHEARD = universe.SP500[:2]


def _bars(line: Line, day: date, close: int) -> tuple[Bar, ...]:
    """Sessions before the day, no two running at one price."""
    days = venues.sessions(line.venue, day - timedelta(20), day - timedelta(1))
    prices = [Decimal(close + n % 3) for n in range(len(days))]
    return tuple(Bar(d, p, p, p, p, 1000) for d, p in zip(days, prices, strict=True))


def test_the_nightly_asks_the_broker_first_and_the_archive_fills_only_what_it_lacks(
    tmp_path: Path,
) -> None:
    """The broker's days are kept as the broker's; a line it refuses is the archive's."""
    asked: list[int] = []

    def broker(lines: Sequence[Line], day: date) -> dict[Line, Answer]:
        asked.append(len(lines))
        return {ln: _bars(ln, day, 100)[1:] if ln == HELD else Refused("not heard") for ln in lines}

    lines = universe.SP500[: history.MOST + 1]
    said = universe.nightly(tmp_path, DAY, lines, lambda ln, d: _bars(ln, d, 101), broker=broker)
    assert sum(asked) == len(lines)
    assert max(asked) <= history.MOST
    assert f"{len(lines) - 1} lines the broker did not answer" in said
    found = sqlite3.connect(bars.files(tmp_path / bars.LIVE)[bars.DAILY])
    query = "SELECT source, count(*) FROM bar WHERE symbol = ? GROUP BY source"
    count = len(_bars(HELD, DAY, 1))
    ibkr, free = bars.Source.IBKR.value, bars.Source.ARCHIVE.value
    assert dict(found.execute(query, (HELD.symbol,))) == {ibkr: count - 1, free: 1}
    assert dict(found.execute(query, (UNHEARD.symbol,))) == {free: count}
    found.close()
