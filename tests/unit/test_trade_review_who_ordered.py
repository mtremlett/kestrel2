"""trade_review: a sale its rule did not order is told as what it was and counted apart, and every
limit the buy gate asks is judged or named as not checked."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_running import MON, _desk
from test_running_say_review import unhurried

from desk import book, gateway, orders, running
from desk.broker import Fill
from desk.store_parts import Bar

FRIDAY = MON.date() - timedelta(days=3)
THURSDAY = FRIDAY - timedelta(days=1)
BEFORE = THURSDAY - timedelta(days=1)

patient = pytest.fixture(autouse=True)(unhurried)


def _messages(root: Path, rule: str, sale: str, paid: int = 37, got: int = 37) -> tuple[str, str]:
    """26 IITU bought Thursday by rule and gone on Friday under the sale's order name: its review
    and the week's count, as the desk's own evening step sends them."""
    p = Decimal(37)
    desk, post = _desk(root, IITU=[Bar(d, p, p, p, p, 10**7) for d in (THURSDAY, FRIDAY)])
    for on in (THURSDAY, FRIDAY):
        book.record_rates(root, on, {"GBP": Decimal(1)})
    bought = f"{BEFORE:%Y%m%d}-{rule}-IITU"
    (root / "sizes.csv").write_text(
        "order_id,shares,price,rate,stop,cost,at_risk,counted\n"
        f"{bought},26,37,1,33,962,104,37\n",
        encoding="utf-8",
    )
    if sale == "stop":
        sale = f"{bought}-stop"
        (root / "stops.csv").write_text(f"stop,level\n{sale},37\n", encoding="utf-8")
    book._record(
        root,
        [
            Fill("b.01", bought, "IITU", 26, Decimal(paid), THURSDAY),
            Fill("s.01", sale, "IITU", -26, Decimal(got), FRIDAY),
        ],
    )
    evening = datetime(FRIDAY.year, FRIDAY.month, FRIDAY.day, 21, 30, tzinfo=UTC)
    running._say(desk, evening, gateway.Known(gateway.State.READY, "ready"))
    texts = [str(c.args[0]) for c in post.call_args_list]
    (review,) = [t for t in texts if "IITU closed" in t]
    (week,) = [t for t in texts if "This week" in t]
    return review, week


def test_trade_review_names_who_ordered_a_sale_and_every_limit_the_buy_gate_asks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    day = f"{THURSDAY:%Y%m%d}"
    for rule, sale, who in (
        ("rsi2", f"{day}-goflat-IITU", "go flat"),
        ("zoo_x", f"{day}-zoo_down-IITU", "stand-down"),
        ("rsi2", "stop", "its stop"),
    ):
        review, week = _messages(tmp_path / who.replace(" ", ""), rule, sale)
        assert who in review and "exit not judged" in review, review
        assert "; rules kept" not in review, review
        assert "left late" not in review and "left early" not in review, review
        assert "0 kept" in week and "0 broke" in week, week
        assert "1 apart: their exit was not judged" in week, week
        assert ("the sale's cost" in review) is (sale != "stop"), review
        assert ("the cost of 1 not fully checked" in week) is (sale != "stop"), week
        if sale != "stop":  #: sold at an hour not kept, three below the open: no break of its own
            review, week = _messages(tmp_path / f"fell {who}", rule, sale, got=34)
            assert "broken" not in review and "the sale's cost" in review, review
            assert "0 broke" in week and "1 apart" in week, week

    review, week = _messages(tmp_path / "dear", "rsi2", f"{day}-goflat-IITU", paid=40)
    assert "go flat" in review and "cost over model" in review, review
    assert "1 broke" in week and "apart:" not in week, week

    review, week = _messages(tmp_path / "rule", "rsi2", f"{day}-rsi2-IITU-sale")
    assert "; rules kept" in review and "exit not judged" not in review, review
    assert "1 kept" in week and "apart:" not in week, week
    for words in (review, week):
        named = ("correlation", "new lines", "liquidity", "buys a line", "room", "open risk")
        assert [x for x in named if x not in words] == [], words

    monkeypatch.setitem(orders.BUY_LIMITS, "_planted", ("a planted limit",))
    review, week = _messages(tmp_path / "planted", "rsi2", f"{day}-rsi2-IITU-sale")
    assert "a planted limit" in review and "a planted limit" in week, (review, week)
