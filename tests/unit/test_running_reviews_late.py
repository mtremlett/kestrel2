"""A closed trade whose closing price comes a day late is still reviewed, once."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from test_running import MON, _desk

from desk import book, gateway, running
from desk.broker import Fill
from desk.store_parts import Bar


def test_a_review_whose_closing_price_comes_next_day_is_told_once(tmp_path: Path) -> None:
    monday = MON.replace(hour=19, minute=0)
    today, friday = monday.date(), monday.date() - timedelta(days=3)
    tuesday, d38 = monday + timedelta(days=1), Decimal(38)
    series = [Bar(friday, d38, d38, d38, d38, 900)]
    desk, post = _desk(tmp_path, IITU=series)
    for on in (friday, today, tuesday.date()):
        book.record_rates(tmp_path, on, {"GBP": Decimal(1)})
    bought = f"{friday:%Y%m%d}-rsi2-IITU"
    buy = Fill("b.01", bought, "IITU", 26, Decimal(37), friday)
    book._record(tmp_path, [buy, Fill("s.01", f"{bought}-stop", "IITU", -26, Decimal(33), today)])

    def reviews() -> list[str]:
        return [str(c.args[0]) for c in post.call_args_list if "IITU closed" in str(c.args[0])]

    ready = gateway.Known(gateway.State.READY, "ready")
    running._say(desk, monday, ready)
    assert not reviews()
    series.append(Bar(today, d38, d38, d38, d38, 900))
    running._say(desk, tuesday, ready)
    running._say(desk, tuesday + timedelta(minutes=30), ready)
    assert len(reviews()) == 1, "the closed trade was not reviewed exactly once"
    assert f"sold {today:%d %b}" in reviews()[0]
