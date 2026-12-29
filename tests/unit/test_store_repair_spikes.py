"""The repair's scan names a price that jumps for one day and comes back (RB-523)."""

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
GEARED = next(x for x in POLLED_LINES if x.leverage > 1)
DAYS = [date(2026, 12, 7) + timedelta(n) for n in range(5)]


def _store(home: Path, closes: str, line: Line = LINE) -> Path:
    path = home / bars.LIVE
    path.parent.mkdir(parents=True)
    sound = Decimal(100)
    with bars.writing(path, Source.IBKR) as held:
        held.daily(line, [Bar(day, sound, sound, sound, sound, 1000) for day in DAYS])
    with closing(sqlite3.connect(home / bars.HISTORY)) as raw:
        for day, close in zip(DAYS, closes.split(), strict=True):
            raw.execute(
                "UPDATE bar SET open = ?, high = ?, low = ?, close = ? WHERE symbol = ? AND at = ?",
                (close, close, close, close, line.symbol, day.toordinal()),
            )
        raw.commit()
    return path


def _unasked(_line: Line, _first: date, _last: date) -> Sequence[Bar]:
    raise AssertionError("a scan asks no price source")


def test_the_scan_names_a_plain_lines_day_that_jumps_and_comes_straight_back(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for name, closes in (("up", "100 101 140 102 101"), ("down", "100 101 60 102 101")):
        assert store_repair.main(_store(tmp_path / name, closes), ["SCAN"], _unasked) == 0
        said = capsys.readouterr().out
        assert f"SPIKE DAYS {LINE.venue} {LINE.symbol}: {DAYS[2]}" in said, said
    quiet = [("stays", "100 101 140 141 142", LINE), ("geared", "100 101 140 102 101", GEARED)]
    quiet.append(("apart", "100 101 200 140 141", LINE))  # the two sides differ by over a quarter
    for name, closes, line in quiet:
        assert store_repair.main(_store(tmp_path / name, closes, line), ["SCAN"], _unasked) == 0
        assert "SPIKE DAYS" not in capsys.readouterr().out
