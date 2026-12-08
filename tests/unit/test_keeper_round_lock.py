"""The keeper's five-minute round never touches the long database: the greenkeeper may hold its
write lock for a whole pass (O349, 7 Dec: five 240 s kills inside the round's roll), and the
round's bars still land in the short one. Only `--roll` copies them across, a roll behind."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from desk import bars, keeper, keeper_live
from desk.bars import Five, Source
from desk.lines import Line

NOW = datetime(2026, 11, 16, 10, tzinfo=UTC)  #: a Monday, London in session
LINE = Line("BBB", "LSE", "GBP", 1)


def test_a_held_lock_on_the_long_database_never_stops_a_keeper_round(tmp_path: Path) -> None:
    hot, price = tmp_path / keeper.HOT, Decimal(5)
    earlier, bar = NOW - timedelta(minutes=10), NOW - timedelta(minutes=5)
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(LINE, (Five(earlier, price, price, price, price, 1),))
    long = bars.files(hot)[bars.DAILY]
    assert keeper_live.roll(hot).startswith("roll: 1 bars")  # the long database is made

    def five(_line: Line, _when: datetime) -> tuple[Five, ...]:
        return (Five(bar, price, price, price, price, 2),)

    with closing(sqlite3.connect(long, timeout=0)) as greenkeeper:
        greenkeeper.execute("BEGIN IMMEDIATE")  # a greenkeeper pass in flight
        said, missed = keeper.keep(
            tmp_path, NOW, (LINE,), five=five, back=five, every=(), series=(), clock=lambda: 0.0
        )
        greenkeeper.rollback()
    assert missed == [] and said[0].startswith("LSE: five-minute round: 1 of 1 lines kept")
    assert [b.start for b in bars.five(hot, LINE, earlier, NOW)] == [earlier, bar]
    assert [b.start for b in bars.five(long, LINE, earlier, NOW)] == [earlier]  # a roll behind
    assert keeper.main(tmp_path, NOW, ["--roll"]) == 0  # the lock gone, `--roll` copies it
    assert [b.start for b in bars.five(long, LINE, earlier, NOW)] == [earlier, bar]
