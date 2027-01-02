"""A sale its rule did not order is told as what it was, and every unchecked gate limit is named."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_running import MON, _desk
from test_running_say_review import unhurried

from desk import book, gateway, intraday, orders, running
from desk.broker import Fill
from desk.store_parts import Bar

FRIDAY = MON.date() - timedelta(days=3)
THURSDAY = FRIDAY - timedelta(days=1)
WEDNESDAY = THURSDAY - timedelta(days=1)

patient = pytest.fixture(autouse=True)(unhurried)


def _messages(root: Path, rule: str, kind: str, got: str) -> tuple[str, str]:
    """26 IITU bought Thursday at 37 by rule and sold Friday at got, Friday having opened at 39,
    by the sale of that kind: its review and the week's count, as the evening step sends them."""
    d37, d39, price = Decimal(37), Decimal(39), Decimal(got)
    bars = [
        Bar(THURSDAY, d37, d37, d37, d37, 900),
        Bar(FRIDAY, d39, max(d39, price), min(d39, price), price, 900),
    ]
    desk, post = _desk(root, IITU=bars)
    for on in (THURSDAY, FRIDAY):
        book.record_rates(root, on, {"GBP": Decimal(1)})
    bought = f"{WEDNESDAY:%Y%m%d}-{rule}-IITU"
    (root / "sizes.csv").write_text(
        "order_id,shares,price,rate,stop,cost,at_risk,counted\n"
        f"{bought},26,37,1,33,962,104,37\n",
        encoding="utf-8",
    )
    sold = f"{THURSDAY:%Y%m%d}-{kind}-IITU"
    if kind == "stop":
        sold = f"{bought}-stop"
        (root / "stops.csv").write_text(f"stop,level\n{sold},{got}\n", encoding="utf-8")
    buy = Fill("b.01", bought, "IITU", 26, d37, THURSDAY)
    book._record(root, [buy, Fill("s.01", sold, "IITU", -26, price, FRIDAY)])
    evening = (MON - timedelta(days=3)).replace(hour=21, minute=30)
    running._say(desk, evening, gateway.Known(gateway.State.READY, "ready"))
    texts = [str(c.args[0]) for c in post.call_args_list]
    (review,) = [t for t in texts if "IITU closed" in t]
    (week,) = [t for t in texts if "This week" in t]
    return review, week


def test_trade_review_names_who_ordered_a_sale_and_every_limit_the_buy_gate_asks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    listed = {"gate": ("lines held", "room"), "_planted": ("planted limit",)}
    monkeypatch.setattr(orders, "BUY_LIMITS", listed, raising=False)
    zoo = next(iter(intraday.ZOO_DAILY))
    cases = [
        ("rsi2", "goflat", "39", "go flat"),
        ("rsi2", f"{book.Side.DESK.value}_goflat", "39", "go flat"),
        (zoo, f"{book.Side.ZOO.value}_goflat", "39", "go flat"),
        (zoo, "zoo_down", "39", "stand-down"),
        ("rsi2", "stop", "39", "its stop"),
    ]
    for number, (rule, kind, got, who) in enumerate(cases):
        review, week = _messages(tmp_path / str(number), rule, kind, got)
        assert who in review and "exit not judged" in review, review
        assert "left late" not in review and "left early" not in review, review
        assert review.count("rules kept") == review.count("other rules kept"), review
        assert "planted limit" in review and "risk a trade" in review, review
        assert "0 kept" in week and "0 broke" in week and "apart" in week, week
    for number, (rule, kind) in enumerate([("rsi2", "goflat"), (zoo, "zoo_down")]):
        review, week = _messages(tmp_path / f"dear{number}", rule, kind, "36")
        assert "cost over model" in review and "broken" in review, review
        assert "1 broke" in week, week
