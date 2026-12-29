"""A buy that filled in parts is reviewed at its whole size."""

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

from desk import book, book_parts2, gateway, messenger
from desk.broker import Fill
from desk.lines import LINES
from desk.orders import Order

READY = gateway.Known(gateway.State.READY, "ready")
MON, WED = date(2026, 11, 16), date(2026, 11, 18)


def _told(root: Path, parts: tuple[int, ...]) -> str:
    """Friday's words for a buy of ten filled in the parts given, all sold on Wednesday."""
    line = next(x for x in LINES if x.symbol == "IITU")
    ref, price = "20261116-rsi2-IITU", Decimal("37.55")
    root.mkdir()
    book_parts2.keep_size(root, Order(ref, line, 10, price, Decimal(1), Decimal(36)))
    for day in (MON, WED):
        book.record_rates(root, day, {"GBP": Decimal(1)})
    buys = [Fill(f"b{n}.01", ref, "IITU", q, price, MON) for n, q in enumerate(parts)]
    sale = Fill("s.01", "20261118-rsi2-IITU-sale", "IITU", -sum(parts), price, WED)
    book._record(root, [*buys, sale])
    post = Mock(return_value=1)
    messenger.evening(root, datetime(2026, 11, 20, 21, 30, tzinfo=UTC), READY, post)
    return " ".join(str(c.args[0]) for c in post.call_args_list).replace("\n", " ")


def test_a_buy_filled_in_two_parts_is_judged_at_its_whole_size(tmp_path: Path) -> None:
    whole = _told(tmp_path / "whole", (6, 4))
    assert "1 kept their rules and 0 broke them" in whole, whole
    short = _told(tmp_path / "short", (6, 2))
    assert "0 kept their rules and 1 broke them" in short and "wrong size" in short, short
