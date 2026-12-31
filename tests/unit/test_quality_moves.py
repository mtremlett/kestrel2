"""The hourly table's count of recorded moves a database does not hold as recorded."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from desk import bars, quality
from desk.lines import LINES
from desk.store import Bar


def test_the_hourly_table_names_a_recorded_move_a_database_does_not_hold(tmp_path: Path) -> None:
    """RB-1120: the prices and the record of a move disagree, and the line is named."""
    spy = next(line for line in LINES if line.symbol == "SPY")
    days = [date(2026, 11, d) for d in (9, 10, 11, 12, 13, 16)]
    price = Decimal(300)
    path = tmp_path / bars.LIVE
    with bars.writing(path, bars.Source.IBKR) as out:
        out.days(spy, [Bar(d, price, price + 1, price - 1, price, 1000) for d in days])
    now = datetime(2026, 11, 17, tzinfo=UTC)

    def shown(recorded: str, day: date = days[3]) -> str:
        line = replace(spy, real_moves=frozenset({(day, Decimal(recorded))}))
        paths = {bars.HISTORY: path.with_name(bars.HISTORY), bars.LIVE: path}
        return quality.table(paths, [line], now)

    odd = shown("250")
    assert "recorded moves not held: 1, the first SPY 2026-11-12" in odd, odd
    held = shown("300")
    assert "market_live.db recorded moves not held: 0" in held, held
    unseen = shown("250", date(2026, 11, 6))
    assert "market_live.db recorded moves not held: 0, not known for 1 with no bar" in unseen
