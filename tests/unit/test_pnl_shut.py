"""The hourly message on a day one market is shut: its lines are shut, not without a price."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from desk import bars, book, pnl
from desk.bars import Five
from desk.broker import Fill
from desk.lines import LINES, YARDSTICK
from desk.store import Bar

ONE = (Decimal(100),) * 4
RATES = {"GBP": Decimal(1), "USD": Decimal("0.8")}


def _said(root: Path, last: date, today: date) -> str:
    """The message at 15:00 on `today` with 589 VHYG and 2 AAPL held from `last`'s close, a bar
    of today for AAPL alone."""
    held = {line.symbol: line for line in LINES if line.symbol in ("AAPL", "VHYG")}
    root.mkdir()
    desk, hot = root / "desk", root / "hot.db"
    desk.mkdir()
    start = datetime(today.year, today.month, today.day, 14, 50, tzinfo=UTC)
    with bars.writing(hot) as kept:
        kept.five(held["AAPL"], [Five(start, *ONE, 9)])
    book.record_rates(desk, last, RATES)
    bought = [("e.01", "VHYG", 589), ("f.01", "AAPL", 2)]
    book._record(desk, [Fill(e, f"b-{s}", s, n, Decimal(100), last) for e, s, n in bought])
    daily = {line: [Bar(last, *ONE, 9)] for line in (*held.values(), YARDSTICK)}
    now = datetime(today.year, today.month, today.day, 15, tzinfo=UTC)
    return pnl.told(desk, hot, daily, RATES, Decimal(234_000), now)


def test_on_a_day_a_market_is_shut_its_lines_read_shut_and_none_is_warned_of(
    tmp_path: Path,
) -> None:
    """Mon 28 Dec 2026: London shut, New York open."""
    said = _said(tmp_path / "shut", date(2026, 12, 24), date(2026, 12, 28))
    assert "No fresh price" not in said, said
    rows = said.splitlines()
    assert any("VHYG 589 sh" in row and "shut today" in row for row in rows), said
    assert any("Holding the market" in row and "shut today" in row for row in rows), said
    assert any("AAPL 2 sh" in row and "%" in row for row in rows), said
    open_ = _said(tmp_path / "open", date(2026, 11, 13), date(2026, 11, 16))
    assert "No fresh price for VHYG, the market" in open_, "an open market is warned of as before"
    assert "shut today" not in open_
