"""A trade closed today is told to him once, as its review line: worst and best while held."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from test_running import MON, _desk

from desk import book, gateway, running
from desk.broker import Fill
from desk.store_parts import Bar


def test_a_trade_closed_today_is_told_once_with_its_worst_and_best_while_held(
    tmp_path: Path,
) -> None:
    now = MON.replace(hour=19, minute=0)
    today = now.date()
    friday = today - timedelta(days=3)
    root = tmp_path / "desk"
    bars = [
        Bar(friday, Decimal("37.00"), Decimal("37.60"), Decimal("36.10"), Decimal("37.50"), 900),
        Bar(today, Decimal("37.50"), Decimal("38.90"), Decimal("37.20"), Decimal("38.40"), 900),
    ]
    desk, post = _desk(root, IITU=bars)
    for day in (friday, today):
        book.record_rates(root, day, {"GBP": Decimal(1)})
    book._record(
        root,
        [
            Fill("b.01", f"{friday:%Y%m%d}-rsi2-IITU", "IITU", 26, Decimal("37.55"), friday),
            Fill("s.01", f"{now:%Y%m%d}-rsi2-IITU-sale", "IITU", -26, Decimal("38.40"), today),
        ],
    )
    ready = gateway.Known(gateway.State.READY, "ready")
    for _ in range(2):  # told once: a second step that evening tells it no more
        running._say(desk, now, ready)
    said = [str(c.args[0]) for c in post.call_args_list]
    review = [s for s in said if "IITU" in s and "36.10" in s and "38.90" in s]
    assert len(review) == 1, f"no single review line of the closed IITU trade among {said}"


def test_a_closed_trade_waits_for_its_market_to_shut_and_its_days_bar(tmp_path: Path) -> None:
    root, ready = tmp_path / "desk", gateway.Known(gateway.State.READY, "ready")
    today = MON.date()
    old = Bar(today - timedelta(days=3), Decimal(37), Decimal(38), Decimal(36), Decimal(37), 9)
    new = Bar(today, Decimal(37), Decimal(39), Decimal(36), Decimal(38), 9)
    desk, post = _desk(root, IITU=[old])
    book.record_rates(root, today, {"GBP": Decimal(1)})
    buy = Fill("b.02", "x-rsi2-IITU", "IITU", 26, Decimal("37.55"), old.day)
    book._record(root, [buy, Fill("s.02", "y-rsi2-IITU", "IITU", -26, Decimal(38), today)])
    for hour in (10, 19):  # market open; then shut but today's bar not yet in
        running._say(desk, MON.replace(hour=hour), ready)
    assert not [c for c in post.call_args_list if "closed" in str(c.args[0])]
    desk, post = _desk(root, IITU=[old, new])
    running._say(desk, MON.replace(hour=10), ready)  # the bar is in, the market still open
    assert not [c for c in post.call_args_list if "closed" in str(c.args[0])]
