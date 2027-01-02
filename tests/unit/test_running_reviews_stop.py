"""A closed trade its own stop sold left when its rule said: it is not told as left late."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_running import MON, _desk
from test_running_say_review import unhurried

from desk import book, gateway, running
from desk.broker import Fill
from desk.store_parts import Bar

patient = pytest.fixture(autouse=True)(unhurried)


def _told(root: Path, ruled: date) -> str:
    """The review of a trade bought Friday, decided on a day, and sold Monday by its stop."""
    now = MON.replace(hour=19, minute=0)
    today, friday = now.date(), now.date() - timedelta(days=3)
    d38 = Decimal(38)
    desk, post = _desk(root, IITU=[Bar(on, d38, d38, d38, d38, 900) for on in (friday, today)])
    for on in (friday, today):
        book.record_rates(root, on, {"GBP": Decimal(1)})
    bought = f"{ruled:%Y%m%d}-rsi2-IITU"
    (root / "sizes.csv").write_text(
        "order_id,shares,price,rate,stop,cost,at_risk,counted\n"
        f"{bought},26,37,1,33,962,104,37\n",
        encoding="utf-8",
    )
    buy = Fill("b.01", bought, "IITU", 26, Decimal(37), friday)
    sale = Fill("s.01", f"{bought}-stop", "IITU", -26, Decimal(33), today)
    book._record(root, [buy, sale])
    running._say(desk, now, gateway.Known(gateway.State.READY, "ready"))
    (said,) = [str(c.args[0]) for c in post.call_args_list if "IITU closed" in str(c.args[0])]
    return said


def test_a_trade_sold_by_its_stop_on_a_later_day_is_not_told_as_left_late(tmp_path: Path) -> None:
    thursday = MON.date() - timedelta(days=4)
    kept = _told(tmp_path / "kept", thursday)
    assert "; its stop, exit not judged;" in kept and "left late" not in kept, kept
    late = _told(tmp_path / "late", thursday - timedelta(days=1))
    assert "entered late" in late and "left late" not in late, late
