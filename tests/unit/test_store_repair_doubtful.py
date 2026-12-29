"""A day nobody traded, standing off by the pound's rate, is asked of the broker again (RB-1108)."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, store_repair
from desk.bars import Source
from desk.lines import POLLED_LINES, POUND
from desk.store import Bar

LINE = next(x for x in POLLED_LINES if x.symbol == "5QQQ")
DAYS = [date(2026, 12, 7) + timedelta(n) for n in range(5)]


def _bar(day: date, close: str, volume: int = 1000) -> Bar:
    return Bar(day, *(Decimal(close),) * 4, volume)


def _store(home: Path, volume: int) -> Path:
    """A week of a five times line by the archive, its third day off by the pound's 1.333."""
    path = home / bars.LIVE
    path.parent.mkdir(parents=True)
    with bars.writing(path, Source.IBKR) as held:
        held.days(POUND, [_bar(day, "1.333") for day in DAYS])
    week = [_bar(d, c) for d, c in zip(DAYS, "1.46 1.44 2.047 1.65 1.60".split(), strict=True)]
    week[2] = _bar(DAYS[2], "2.047", volume)
    with bars.writing(path, Source.ARCHIVE) as held:
        held.days(LINE, week)
    with closing(sqlite3.connect(home / bars.HISTORY)) as raw:  # as it stands in the store today
        at = DAYS[2].toordinal()
        raw.execute("DELETE FROM withdrawn WHERE at = ?", (at,))
        raw.execute(
            "INSERT OR REPLACE INTO bar SELECT venue, symbol, span, ?, '2.047', '2.047', '2.047',"
            " '2.047', ?, source FROM bar WHERE symbol = '5QQQ' AND at = ?",
            (at, volume, DAYS[1].toordinal()),
        )
        raw.commit()
    return path


def _closes(path: Path) -> list[str]:
    return [f"{b.close:.3f}" for b in bars.daily(path, LINE)]


def test_a_dollar_day_nobody_traded_is_replaced_by_the_brokers_and_a_traded_day_is_not(
    tmp_path: Path,
) -> None:
    """The broker's answer takes the day, the old row kept with its source; an empty answer leaves
    it held but read by nothing; a refusal, and a run not told to write, change nothing; a day of
    the same size on which shares changed hands is never asked."""
    asked: list[date] = []

    def ask(answer: list[Bar]):  # type: ignore[no-untyped-def]  # a made-up broker
        def given(_line: object, first: date, last: date) -> list[Bar]:
            asked.extend((first, last))
            return answer

        return given

    true = [_bar(DAYS[2], "1.54")]
    dry = _store(tmp_path / "dry", 0)
    told = store_repair.mend_doubtful(dry, LINE, ask(true), write=False)
    assert [d for d, _, _ in told.changed] == [DAYS[2]] and _closes(dry)[2] == "2.047"
    path = _store(tmp_path / "given", 0)
    done = store_repair.mend_doubtful(path, LINE, ask(true), write=True)
    assert [(d, f"{was:.3f}", f"{now:.2f}") for d, was, now in done.changed] == [
        (DAYS[2], "2.047", "1.54")
    ]
    assert _closes(path) == ["1.460", "1.440", "1.540", "1.650", "1.600"]
    with closing(sqlite3.connect(path.parent / bars.HISTORY)) as raw:
        kept = raw.execute("SELECT at, source FROM correction WHERE symbol = '5QQQ'").fetchall()
    assert kept == [(DAYS[2].toordinal(), "archive")], "the old value stays, with who gave it"
    none = _store(tmp_path / "none", 0)
    assert store_repair.mend_doubtful(none, LINE, ask([]), write=True).unavailable == (DAYS[2],)
    assert _closes(none) == ["1.460", "1.440", "1.650", "1.600"], "doubtful: read by nothing"

    def refuses(*_: object) -> list[Bar]:
        raise ValueError("the broker refused")

    shut = _store(tmp_path / "shut", 0)
    with pytest.raises(ValueError, match="refused"):
        store_repair.mend_doubtful(shut, LINE, refuses, write=True)
    assert _closes(shut)[2] == "2.047", "a refusal is no answer"
    asked.clear()
    traded = _store(tmp_path / "traded", 500)
    assert store_repair.mend_doubtful(traded, LINE, ask(true), write=True).changed == ()
    assert not asked and _closes(traded)[2] == "2.047"


def test_the_repair_command_asks_for_the_doubtful_days_and_writes_only_when_told(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`5QQQ DOUBTFUL` tells the change, `WRITE` makes it."""
    path = _store(tmp_path / "cli", 0)
    assert store_repair.main(path, ["5QQQ", "DOUBTFUL"], lambda *_: [_bar(DAYS[2], "1.54")]) == 0
    assert "WOULD CHANGE 5QQQ" in capsys.readouterr().out and _closes(path)[2] == "2.047"
    assert (
        store_repair.main(path, ["5QQQ", "DOUBTFUL", "WRITE"], lambda *_: [_bar(DAYS[2], "1.54")])
        == 0
    )
    assert "CHANGED 5QQQ" in capsys.readouterr().out and _closes(path)[2] == "1.540"
