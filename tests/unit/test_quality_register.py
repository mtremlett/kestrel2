"""The quality register and records: the source of each newest bar named, a held close checked
against the broker's price of record."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from desk import bars, quality
from desk.lines import LINES, POLLED_LINES, STUDIED
from desk.store import Bar

SPY = next(line for line in LINES if line.symbol == "SPY")
NOW = datetime(2026, 11, 17, tzinfo=UTC)
DAYS = [date(2026, 11, d) for d in (9, 10, 11, 12, 13, 16)]


def bar(day: date) -> Bar:
    price = Decimal(600 + day.day)
    return Bar(day, price, price + 1, price - 1, price, 1000)


def spy_kept(tmp: Path) -> Path:
    """SPY's six November days, kept as the broker's."""
    with bars.writing(tmp / bars.LIVE, bars.Source.IBKR) as kept:
        kept.days(SPY, [bar(d) for d in DAYS])
    return tmp / bars.LIVE


def test_the_register_names_the_source_of_each_newest_bar(tmp_path: Path) -> None:
    path = spy_kept(tmp_path)
    assert quality.register(path, [SPY]) == ("IBKR paper 1", [])
    with bars.writing(path, bars.Source.BACKFILL) as held:
        held.days(SPY, [bar(date(2026, 11, 17))])
    assert quality.register(path, [SPY]) == ("archive, backfilled 1", ["SPY: archive, backfilled"])


def test_the_register_command_names_a_studied_lines_archive_bar_as_replaced(tmp_path: Path) -> None:
    studied = STUDIED[0]
    with bars.writing(tmp_path / bars.LIVE, bars.Source.IBKR) as held:
        for line in POLLED_LINES:
            held.days(line, [bar(DAYS[0])])
    with bars.writing(tmp_path / bars.LIVE, bars.Source.BACKFILL) as held:
        held.days(studied, [bar(DAYS[1])])
    assert studied not in LINES
    assert quality.registered(tmp_path) == (
        f"sources: IBKR paper {len(POLLED_LINES) - 1}, archive, backfilled 1; "
        f"replaced: {studied.symbol}: archive, backfilled"
    )


def test_a_held_close_is_checked_against_the_brokers_price_of_record(tmp_path: Path) -> None:
    path = spy_kept(tmp_path)
    first = bar(DAYS[0])
    assert quality.against_record(path, SPY, first) == []
    off = Bar(first.day, first.open, first.high, first.low, first.close + 20, 1)
    assert "held close" in quality.against_record(path, SPY, off)[0]
    assert "no daily bar" in quality.against_record(path, SPY, bar(date(2026, 11, 20)))[0]


def test_the_daily_check_asks_the_broker_for_each_line(tmp_path: Path) -> None:
    path = spy_kept(tmp_path)
    day = quality._last_session(SPY, NOW)
    kept = {b.day: b for b in bars.daily(path, SPY)}
    if day in kept:
        assert quality.check_records(path, [SPY], lambda _l, _d: [kept[day]], NOW) == []
    assert "gave no bar" in quality.check_records(path, [SPY], lambda _l, _d: [], NOW)[0]
