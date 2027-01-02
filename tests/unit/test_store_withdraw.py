"""Withdrawing days held in another unit has a part of its own, which the repair command uses."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from contextlib import closing
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, store_repair, store_withdraw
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


def test_the_withdrawal_has_its_own_part_that_the_repair_command_uses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    stray = _store(tmp_path / "stray", "100 101 10 10.1 10.2 102 67 99")
    first, last = DAYS[1], DAYS[6]

    # the part alone tells the stretch's days in another unit
    found = store_withdraw.strays(bars.daily(stray, LINE), first, last)
    named = sorted(bar.day for _, run in found for bar in run)
    assert named == DAYS[2:5]

    # the repair command, asked the same stretch, tells the same days and withdraws nothing
    assert store_repair.main(stray, [LINE.symbol, str(first), str(last), "WITHDRAW"], _unasked) == 0
    told = capsys.readouterr().out
    said = [line for line in told.splitlines() if line.startswith("WOULD WITHDRAW")]
    assert [line.split(": ")[0] for line in said] == [
        f"WOULD WITHDRAW {LINE.symbol} {day}" for day in named
    ]
    assert _read(stray) == DAYS

    # writing through the part takes the same days out of what is read
    store_withdraw.withdraw(stray, LINE, first, last, write=True)
    assert _read(stray) == [day for day in DAYS if day not in named]

    # the repair command no longer holds the withdrawal itself
    assert not hasattr(store_repair, "_strays")
    assert not hasattr(store_repair, "_levels")
    assert not hasattr(store_repair, "_returns")
