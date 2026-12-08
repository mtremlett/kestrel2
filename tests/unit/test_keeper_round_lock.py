"""A keeper round never rolls (O349): only `--roll` copies the short database to the long one,
so another writer's lock on the long database never stops a round, and readers of the long
database lag one roll."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, keeper
from desk.bars import Five, Source
from desk.lines import Line


def test_a_held_lock_on_the_long_database_never_stops_a_keeper_round(tmp_path: Path) -> None:
    """The keeper FAILED 5 times on 7 Dec, killed at 240 s inside the round's roll while the
    greenkeeper held the long database: a round beside a held lock ends, its bars kept."""
    hot, now, line = (
        tmp_path / keeper.HOT,
        datetime(2026, 11, 16, 10, 5, tzinfo=UTC),
        Line("BBB", "LSE", "GBP", 1),
    )
    newest, price = now - timedelta(minutes=5), Decimal(5)
    with bars.writing(hot, Source.IBKR) as kept:  # both databases made
        kept.five(line, ())
    long = bars.files(hot)[bars.DAILY]
    with closing(sqlite3.connect(long, timeout=0)) as greenkeeper:
        greenkeeper.execute("BEGIN IMMEDIATE")  # a greenkeeper write in flight, never ended
        _, missed = keeper.keep(
            tmp_path,
            now,
            [line],
            five=lambda _line, at: (
                Five(at - timedelta(minutes=5), price, price, price, price, 1),
            ),
            clock=lambda: 0.0,
            series=(),
            back=lambda _line, _at: (),
            every=(),
        )
        greenkeeper.rollback()
    assert missed == []
    assert [b.start for b in bars.five(hot, line, newest, now)] == [newest]
    with pytest.raises(LookupError):  # the long database lags one roll
        bars.five(long, line, newest, now)
    assert keeper.main(tmp_path, now, ["--roll"]) == 0
    assert [b.start for b in bars.five(long, line, newest, now)] == [newest]
