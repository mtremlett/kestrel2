"""Each leg of a closed daily trade is judged at the price its own rule fills at."""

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

FRIDAY = MON.date() - timedelta(days=3)
THURSDAY = FRIDAY - timedelta(days=1)
WEDNESDAY = THURSDAY - timedelta(days=1)

patient = pytest.fixture(autouse=True)(unhurried)


def _bar(day: date, opened: str, close: str) -> Bar:
    first, last = Decimal(opened), Decimal(close)
    return Bar(day, first, max(first, last) + 2, min(first, last) - 2, last, 900)


def _review(root: Path, thursday_open: str, bought: str, friday_open: str, same_day: bool) -> str:
    """26 IITU bought Thursday and sold Friday at 39, the sale decided at Thursday's close of 39;
    the buy decided at a close of 37, on Wednesday (next open) or Thursday itself (same close)."""
    decided = THURSDAY if same_day else WEDNESDAY
    bars = [
        _bar(WEDNESDAY, "37", "37"),
        _bar(THURSDAY, thursday_open, "37" if same_day else "39"),
        _bar(FRIDAY, friday_open, "39"),
    ]
    desk, post = _desk(root, IITU=bars)
    for on in (WEDNESDAY, THURSDAY, FRIDAY):
        book.record_rates(root, on, {"GBP": Decimal(1)})
    buy = f"{decided:%Y%m%d}-rsi2-IITU"
    (root / "sizes.csv").write_text(
        f"order_id,shares,price,rate,stop,cost,at_risk,counted\n{buy},26,37,1,33,962,104,37\n",
        encoding="utf-8",
    )
    sale = f"{THURSDAY:%Y%m%d}-rsi2-IITU-sale"
    for name, bar in ((buy, bars[1 if same_day else 0]), (sale, bars[1])):
        made = book.intend(root, name, ("rsi2", "IITU", bar.day), bar)
        book.chain(root, made, book.Sent(name, 26, None))
    book._record(
        root,
        [
            Fill("b.01", buy, "IITU", 26, Decimal(bought), THURSDAY),
            Fill("s.01", sale, "IITU", -26, Decimal(39), FRIDAY),
        ],
    )
    evening = (MON - timedelta(days=3)).replace(hour=21, minute=30)
    running._say(desk, evening, gateway.Known(gateway.State.READY, "ready"))
    (review,) = [str(c.args[0]) for c in post.call_args_list if "IITU closed" in str(c.args[0])]
    return review


def test_each_leg_is_judged_at_the_price_its_own_rule_fills_at(tmp_path: Path) -> None:
    cases = {
        "gap up, filled at the open": ("38", "38", "39", False, False),
        "gap up, then a slip": ("38", "38.5", "39", False, True),
        "sold under a higher open": ("37", "37", "40", False, True),
        "same close": ("36", "37", "39", True, False),
    }
    told = {}
    for name, (opened, bought, friday, same_day, dear) in cases.items():
        (root := tmp_path / name).mkdir()
        told[name] = review = _review(root, opened, bought, friday, same_day)
        assert ("cost over model" in review) is dear, f"{name}: {review}"
    gap = told["gap up, filled at the open"]
    assert "buy's night: 37 to the open 38, +2.70%; lost 2.70% on 37 at sending" in gap, gap
    sold = told["sold under a higher open"]
    assert "sale's night: 39 to the open 40, +2.56%; lost 0.00% on 39 at sending" in sold, sold
    assert "buy's night" not in told["same close"], told["same close"]
