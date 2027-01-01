"""A closed trade whose closing price is held only the next day is still reviewed, once."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from test_running import MON, _desk

from desk import book, gateway, keeper, running, running_reviews
from desk.broker import Fill
from desk.running_notes import Saved
from desk.store_parts import Bar


def test_a_review_whose_closing_price_comes_next_day_is_told_once(tmp_path: Path) -> None:
    monday = MON.replace(hour=19, minute=0)
    today, friday = monday.date(), monday.date() - timedelta(days=3)
    d38, d9 = Decimal(38), Decimal(9)
    bars = [Bar(on, d38, d38, d38, d38, 900) for on in (friday, today)]
    bars.append(Bar(today + timedelta(days=1), d9, d9, d9, d9, 900))  #: after the sale
    early, early_post = _desk(tmp_path, IITU=bars[:1])
    for on in (friday, today):
        book.record_rates(tmp_path, on, {"GBP": Decimal(1)})
    bought = f"{friday:%Y%m%d}-rsi2-IITU"
    (tmp_path / "sizes.csv").write_text(
        "order_id,shares,price,rate,stop,cost,at_risk,counted\n"
        f"{bought},26,37,1,33,962,104,37\n",
        encoding="utf-8",
    )
    buy = Fill("b.01", bought, "IITU", 26, Decimal(37), friday)
    sale = Fill("s.01", f"{bought}-stop", "IITU", -26, Decimal(33), today)
    book._record(tmp_path, [buy, sale])
    ready = gateway.Known(gateway.State.READY, "ready")
    running._say(early, monday, ready)
    assert not [c for c in early_post.call_args_list if "IITU closed" in str(c.args[0])]

    whole, post = _desk(tmp_path, IITU=bars)

    def held(day: date) -> Saved:
        if day > today + timedelta(days=1):  #: Tuesday's own close is late in its turn
            raise keeper.Stale(f"no bars before {day}")
        return whole.held(day)

    late = replace(whole, held=held)
    running_reviews.closed_review(late, monday + timedelta(days=8), post)
    assert not post.call_args_list, "a sale over a week old is history, not news"
    running._say(late, monday + timedelta(days=1), ready)
    running._say(late, monday + timedelta(days=1, minutes=5), ready)
    said = [str(c.args[0]) for c in post.call_args_list if "IITU closed" in str(c.args[0])]
    assert len(said) == 1, said
    assert f"sold {today:%d %b}: lowest 38, highest 38;" in said[0], said
