"""The hourly message still comes when one market's daily prices are not readied."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from desk import bars, book, pnl
from desk.bars import Five
from desk.broker import Fill
from desk.lines import LINES
from desk.store import Bar

FRI, MON = date(2026, 11, 13), date(2026, 11, 16)
AAPL = next(line for line in LINES if line.symbol == "AAPL")


def test_the_hourly_message_names_a_held_line_whose_market_was_not_readied(tmp_path: Path) -> None:
    """London's daily prices are not readied, so the door gives New York's lines alone: the
    message still goes, the London holding named with its shares, no price and no day's pounds."""
    hot, now = tmp_path / "hot.db", datetime(2026, 11, 16, 15, tzinfo=UTC)
    one = (Decimal(100),) * 4
    with bars.writing(hot) as kept:
        kept.five(AAPL, [Five(datetime(2026, 11, 16, 14, 50, tzinfo=UTC), *one, 9)])
    rates = {"GBP": Decimal(1), "USD": Decimal("0.8")}
    for name, on in (("friday", FRI), ("today", MON)):
        desk = tmp_path / name
        desk.mkdir()
        book.record_rates(desk, on, rates)
        book._record(desk, [Fill("e.01", "b-VHYG", "VHYG", 589, Decimal(79), on)])
        said = pnl.told(desk, hot, {AAPL: [Bar(FRI, *one, 9)]}, rates, Decimal(234_000), now)
        rows = said.splitlines()
        assert any("VHYG 589 sh" in row and "no price" in row for row in rows), said
        (day,) = (row for row in rows if " Day " in row)
        assert "not known" in day and "£" not in day, said
        assert rows[-1] == pnl.Mood.TRADING.value, said
