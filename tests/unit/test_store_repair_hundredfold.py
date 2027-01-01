"""A hundredfold that leaves and comes back within days is no market's: one step takes it out of
what is read, and leaves every other jump named for a person (RB-854)."""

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

LINE = next(x for x in POLLED_LINES if x.currency == "GBP" and x.leverage == 1 and not x.splits)
DAYS = [date(2026, 11, 2) + timedelta(n) for n in range(40) if n % 7 < 5]


def _store(home: Path, closes: Sequence[str]) -> Path:
    """The line's days written sound, then set to the closes as they stand in the store today."""
    path = home / bars.LIVE
    path.parent.mkdir(parents=True, exist_ok=True)
    sound = Decimal(100)
    with bars.writing(path, Source.IBKR) as held:
        held.daily(LINE, [Bar(day, sound, sound, sound, sound, 1000) for day in DAYS])
    with closing(sqlite3.connect(home / bars.HISTORY)) as raw:
        for day, close in zip(DAYS, closes, strict=True):
            raw.execute(
                "UPDATE bar SET open = ?, high = ?, low = ?, close = ? WHERE symbol = ? AND at = ?",
                (close, close, close, close, LINE.symbol, day.toordinal()),
            )
        raw.commit()
    return path


def _unasked(_line: Line, _first: date, _last: date) -> Sequence[Bar]:
    raise AssertionError("the step asks no price source")


def test_the_step_withdraws_only_a_hundredfold_there_and_back_and_counts_the_rest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    closes = ["3.5"] * len(DAYS)
    closes[5:8] = ["350"] * 3  # pence kept as pounds, there and back
    closes[12] = "14"  # a one-day fourfold: left for a person
    closes[14:20] = ["350"] * 6  # longer than five days: left for a person
    closes[26:] = ["350"] * len(closes[26:])  # a step that stays: left for a person
    path = _store(tmp_path, closes)

    assert store_repair.main(path, ["HUNDREDFOLD", "WRITE"], _unasked) == 0

    assert [bar.day for bar in bars.daily(path, LINE)] == [*DAYS[:5], *DAYS[8:]]
    said = capsys.readouterr().out
    assert all(f"WITHDRAWN {LINE.symbol} {day}" in said for day in DAYS[5:8])
    assert "LEFT FOR A PERSON: 5 moves over three times on 1 lines" in said


def test_the_step_is_told_first_and_takes_pounds_kept_as_pence_too(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    closes = ["350"] * len(DAYS)
    closes[5:8] = ["3.5"] * 3  # pounds kept as pence, there and back: the other way round
    closes[12:18] = ["3.5"] * 6  # a hundredfold six days long: left for a person
    path = _store(tmp_path, closes)

    assert store_repair.main(path, ["HUNDREDFOLD"], _unasked) == 0
    assert len(bars.daily(path, LINE)) == len(DAYS)  # nothing written unless told
    said = capsys.readouterr().out
    assert all(f"WOULD WITHDRAW {LINE.symbol} {day}" in said for day in DAYS[5:8])
    assert f"WOULD WITHDRAW {LINE.symbol} {DAYS[12]}" not in said

    assert store_repair.main(path, ["HUNDREDFOLD", "WRITE"], _unasked) == 0
    assert [bar.day for bar in bars.daily(path, LINE)] == [*DAYS[:5], *DAYS[8:]]
