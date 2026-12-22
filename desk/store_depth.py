"""store_depth - HOW FAR BACK EACH SHORT TIMEFRAME IS OWED: its source's depth to a first bar."""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

from desk import bars
from desk.spans import EPOCH, FIVE

#: calendar days back from today the free source holds each short timeframe
HELD_BACK = {"1m": 30, "2m": 60, FIVE: 60, "10m": 60, "15m": 60}

FROM_1M = ("2m", "10m")  #: rolled from 1m, owed to its first day


def owed_back(first: Mapping[str, date], today: date) -> dict[str, tuple[date, date]]:
    """For each timeframe of a line, by the day of its first held bar: the source's furthest day
    and that first day, where days are owed between them; one already that deep is left out."""
    furthest = {span: today - timedelta(HELD_BACK[span]) for span in first}
    furthest |= {s: min(furthest[s], first["1m"]) for s in FROM_1M if s in first and "1m" in first}
    return {span: (furthest[span], held) for span, held in first.items() if held > furthest[span]}


def record(name: str, frame: str, deep: bool = False) -> str:
    """The note's name for a line's ask: the newest bars' and the ask back to depth are apart."""
    return f"{name}/{frame}" + ("/deep" if deep else "")


def firsts(home: Path, also: tuple[str, ...] = ()) -> dict[tuple[str, str], dict[str, date]]:
    """Each short span's first held day (and that of each span in `also`), in either database."""
    spans = (*HELD_BACK, *also)
    sql = "SELECT venue, symbol, span, min(at) FROM bar WHERE span IN (%s) GROUP BY 1, 2, 3"
    out: dict[tuple[str, str], dict[str, date]] = {}
    for name in (bars.LIVE, bars.HISTORY):
        with closing(sqlite3.connect(f"{(home / name).as_uri()}?mode=ro", uri=True)) as db:
            for venue, symbol, span, at in db.execute(sql % ",".join("?" * len(spans)), spans):
                day = (EPOCH + timedelta(seconds=at)).date()
                held = out.setdefault((venue, symbol), {})
                held[span] = min(day, held.get(span, day))
    return out
