"""A closed trade's sale is set against the cost model, on the review he is sent and in the week."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_running import MON, _desk
from test_running_say_review import unhurried

from desk import book, gateway, running, trade_review
from desk.broker import Fill
from desk.store_parts import Bar

FRIDAY = MON.date() - timedelta(days=3)
THURSDAY = FRIDAY - timedelta(days=1)

patient = pytest.fixture(autouse=True)(unhurried)


def _messages(root: Path, close: str, opened: str, got: str, stop: str | None) -> tuple[str, str]:
    """26 IITU bought Thursday at 37 and gone on Friday at got, by the rule's sale decided at
    Thursday's close, or by the stop resting at stop: its review and the week's count, as the
    desk's own evening step sends them."""
    d37, shut, first, price = Decimal(37), Decimal(close), Decimal(opened), Decimal(got)
    bars = [
        Bar(THURSDAY, d37, max(d37, shut), min(d37, shut), shut, 900),
        Bar(FRIDAY, first, max(first, price), min(first, price), price, 900),
    ]
    desk, post = _desk(root, IITU=bars)
    for on in (THURSDAY, FRIDAY):
        book.record_rates(root, on, {"GBP": Decimal(1)})
    bought = f"{THURSDAY - timedelta(days=1):%Y%m%d}-rsi2-IITU"
    (root / "sizes.csv").write_text(
        "order_id,shares,price,rate,stop,cost,at_risk,counted\n"
        f"{bought},26,37,1,33,962,104,37\n",
        encoding="utf-8",
    )
    left = f"{THURSDAY:%Y%m%d}-rsi2-IITU-sale"
    if stop is None:
        made = book.intend(root, left, ("rsi2", "IITU", FRIDAY), bars[0])
        book.chain(root, made, book.Sent(left, 26, None))
    else:
        left = f"{bought}-stop"
        (root / "stops.csv").write_text(f"stop,level\n{left},{stop}\n", encoding="utf-8")
    sale = Fill("s.01", left, "IITU", -26, price, FRIDAY)
    book._record(root, [Fill("b.01", bought, "IITU", 26, d37, THURSDAY), sale])
    evening = (MON - timedelta(days=3)).replace(hour=21, minute=30)
    running._say(desk, evening, gateway.Known(gateway.State.READY, "ready"))
    texts = [str(c.args[0]) for c in post.call_args_list]
    (review,) = [t for t in texts if "IITU closed" in t]
    (week,) = [t for t in texts if "This week" in t]
    return review, week


@pytest.mark.parametrize(
    ("close", "opened", "got", "stop", "dear"),
    [
        ("39", "39", "38", None, True),
        ("39", "39", "39", None, False),
        ("39", "38", "38", None, False),
        ("37", "37", "34", "35", True),
        ("37", "37", "35", "35", False),
        ("37", "34", "34", "35", False),
    ],
    ids=["dear sale", "fair sale", "gap at the open", "dear stop", "fair stop", "gapped stop"],
)
def test_a_sale_dearer_than_the_model_is_broken_for_cost_and_a_gap_at_the_open_is_not(
    tmp_path: Path, close: str, opened: str, got: str, stop: str | None, dear: bool
) -> None:
    review, week = _messages(tmp_path, close, opened, got, stop)
    assert ("cost over model" in review) is dear, review
    assert ("rules kept" in review) is (stop is None and not dear), review
    assert ("its stop, exit not judged" in review) is (stop is not None), review
    assert "limits not checked" not in review and "sale's cost" not in review, review
    assert "risk" in review and "not checked" in review, review
    assert ("0 kept" in week and "1 broke" in week) is dear, week
    ledger = book.fills(tmp_path)
    blind = trade_review.judged(tmp_path, ledger[1], ledger[0])  #: no opening price is held
    assert blind and not blind.broken and not blind.sale_cost_checked, blind


def test_an_intraday_sale_in_parts_is_judged_on_its_own_bars_close_at_the_quoted_spread(
    tmp_path: Path,
) -> None:
    buy = Fill("b.01", f"{FRIDAY:%Y%m%d}-zoo_x-AAPL-1500B", "AAPL", 2, Decimal(100), FRIDAY)
    sold = f"{FRIDAY:%Y%m%d}-zoo_x-AAPL-1600S"
    flat = Decimal(100)
    bar = Bar(THURSDAY, flat, flat, flat, flat, 900)
    row = f"h\n{buy.order_id},2,100,1,90,200,20,100\n"
    for got, dear in (("99.99", False), ("99.90", True)):
        (root := tmp_path / got).mkdir()
        (root / "sizes.csv").write_text(row, encoding="utf-8")
        book.intend(root, sold, ("zoo_x", "AAPL", FRIDAY), bar)
        first = Fill("s.01", sold, "AAPL", -1, Decimal(got), FRIDAY)
        last = Fill("t.01", sold, "AAPL", -1, Decimal(100), FRIDAY)
        book._record(root, [buy, first, last])
        line = trade_review.judged(root, last, buy)
        assert line and line.sale_cost_checked and line.broken is dear, line
