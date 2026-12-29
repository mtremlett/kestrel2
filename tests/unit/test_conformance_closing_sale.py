"""The order test's closing sale the broker leaves unfilled is tried once more, as a limit."""

from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from desk import book, conformance_parts, listing
from desk.orders import Sale


def test_a_closing_sale_left_unfilled_is_tried_once_more_as_a_limit_sale(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """29 Dec 15:12: the closing sale was accepted, never filled, and the shares stayed."""
    held, sent, fills = {"SMGB": 1}, list[Sale](), [True]
    monkeypatch.setattr(book, "positions", lambda *_: dict(held))
    monkeypatch.setattr(book, "collect", lambda *_: None)
    monkeypatch.setattr(listing, "kept", lambda *_: {})
    monkeypatch.setattr(conformance_parts, "_live", lambda *_: Decimal("5.000"))

    def send(_root: Path, _broker: object, order: Sale, _room: object) -> SimpleNamespace:
        sent.append(order)
        if order.limit is None or not fills[0]:
            return SimpleNamespace(filled=0, reason="not filled")
        held.clear()
        return SimpleNamespace(filled=order.quantity, reason="")

    monkeypatch.setattr(book, "send", send)
    line = next(x for x in conformance_parts.known() if x.symbol == "SMGB")
    run = SimpleNamespace(
        rest=None, second=SimpleNamespace(line=line), today=date(2026, 12, 29), stamp="1505"
    )
    broker = SimpleNamespace(
        cancel=lambda: (), sides=lambda: ((), ()), holdings=lambda: (), stops=lambda: ()
    )
    side = conformance_parts.Side(tmp_path / "conformance", broker, lambda: (), lambda _: None)
    conformance_parts._leave(side, run)  # type: ignore[arg-type]
    assert [s.limit is None for s in sent] == [True, False], f"one market, one limit: {sent}"
    assert sent[1].quantity == 1 and Decimal(0) < (sent[1].limit or 0) < Decimal("5.000")
    held["SMGB"], fills[0] = 1, False  #: the limit unfilled too: said, never a third
    with pytest.raises(ValueError, match="not as found: the book holds"):
        conformance_parts._leave(side, run)  # type: ignore[arg-type]
    assert [s.limit is None for s in sent[2:]] == [True, False]
