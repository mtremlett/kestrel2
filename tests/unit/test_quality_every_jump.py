"""The hourly table names every jump on a watched line, not only the first (RB-854)."""

import sqlite3
from contextlib import closing
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import bars, quality
from desk.lines import LINES
from desk.store import Bar

SPY = next(line for line in LINES if line.symbol == "SPY")
DAYS = [date(2026, 11, d) for d in (9, 10, 11, 12, 13, 16)]


def test_the_table_names_every_jump_on_a_watched_line_not_only_the_first(tmp_path: Path) -> None:
    live = tmp_path / bars.LIVE
    price = Decimal(600)
    with bars.writing(live, bars.Source.IBKR) as held:
        held.days(SPY, [Bar(d, price, price, price, price, 1000) for d in DAYS])
    with closing(sqlite3.connect(bars.files(live)[bars.DAILY])) as db, db:
        for day in (DAYS[1], DAYS[3]):
            db.execute(
                "UPDATE bar SET open='6000', high='6000', low='6000', close='6000' WHERE at=?",
                (day.toordinal(),),
            )
    said = quality._leaps("market.db", live, [SPY])
    assert f"SPY {DAYS[1]}" in said
    assert f"SPY {DAYS[2]}" in said  # under a third of both sides, named like the jumps up
    assert f"SPY {DAYS[3]}" in said
