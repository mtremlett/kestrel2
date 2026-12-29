"""The week's closed paper trades are counted to him on Friday evening."""

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

from desk import book, book_parts2, gateway, messenger
from desk.broker import Fill
from desk.lines import LINES
from desk.orders import Order

READY = gateway.Known(gateway.State.READY, "ready")
MON, TUE, WED = date(2026, 11, 16), date(2026, 11, 17), date(2026, 11, 18)


def _trade(root: Path, name: str, bought: date, sized: bool = True) -> None:
    """One IITU trade ruled in on Monday, bought on the day given and sold on Wednesday."""
    line = next(x for x in LINES if x.symbol == "IITU")
    ref, price = f"20261116-{name}-IITU", Decimal("37.55")
    if sized:
        book_parts2.keep_size(root, Order(ref, line, 10, price, Decimal(1), Decimal(36)))
    for day in (bought, WED):
        book.record_rates(root, day, {"GBP": Decimal(1)})
    buy = Fill(f"{name}b.01", ref, "IITU", 10, price, bought)
    sale = Fill(f"{name}s.01", f"20261118-{name}-IITU-sale", "IITU", -10, price, WED)
    book._record(root, [buy, sale])


def _told(root: Path, day: int, month: int = 11) -> str:
    post = Mock(return_value=1)
    messenger.evening(root, datetime(2026, month, day, 21, 30, tzinfo=UTC), READY, post)
    return " ".join(str(c.args[0]) for c in post.call_args_list).replace("\n", " ")


def test_friday_evening_counts_the_weeks_kept_and_broken_trades(tmp_path: Path) -> None:
    _trade(tmp_path, "rsi2", MON)
    _trade(tmp_path, "trend", TUE)
    assert "kept their rules" not in _told(tmp_path, 19)  #: a Thursday says no week
    told = _told(tmp_path, 20)
    assert "1 kept their rules and 1 broke them" in told, told
    assert "entered late" in told, told


def test_a_trade_with_no_kept_size_is_not_counted_as_kept(tmp_path: Path) -> None:
    _trade(tmp_path, "rsi2", MON, sized=False)
    told = _told(tmp_path, 20)
    assert "1 closed trade could not be judged" in told, told
    assert "kept their rules" not in told and "No closed trade" not in told, told


def test_a_week_ending_on_a_holiday_is_counted_on_its_last_trading_day(tmp_path: Path) -> None:
    assert "No closed trade this week" in _told(tmp_path, 24, 12)  #: 25 December is shut
