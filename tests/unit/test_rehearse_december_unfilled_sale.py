"""December's fault 12: a sale accepted and never filled, and London's order tests stopped."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import test_conformance

from desk import book, paper, rehearse
from desk.broker import Broker, Fill
from desk.orders import Order, Sale, Settings


def test_a_sale_accepted_and_never_filled_twice_never_stops_londons_order_tests(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """21 Dec 08:45 and 08:53: the sale of the one share a died run left was never filled."""
    root, name = tmp_path / "conformance", "20261113-conf8lse0853-VUAG"
    broker = test_conformance._world(monkeypatch)  #: one broker for the morning, as at Gateway
    left = paper.Holding("DU1", "VUAG", "STK", "GBP", Decimal(1))
    monkeypatch.setattr(paper, "whole", lambda _: paper.Account((left,), ()))
    book._record(root, [Fill("e1", name, "VUAG", 1, Decimal(0), test_conformance.FRI)])
    sent, real = list[str](), book.send

    def send(at: Path, to: Broker, order: Order | Sale, room: Settings) -> Any:
        sent.append(order.order_id)
        if "conf8" in order.order_id:
            return SimpleNamespace(filled=0, reason="Cancelled, 0 shares: never filled")
        return real(at, to, order, room)

    monkeypatch.setattr(book, "send", send)
    for minutes in (0, 8):
        broker._day = test_conformance.MON.date()  #: the first run's fall had moved it on a day
        at = test_conformance.MON + timedelta(minutes=minutes)
        sent.clear()
        good = test_conformance._run(tmp_path, at, "london")
        said = capsys.readouterr().out
        assert good == 0, said
        assert "steps done on ISF" in said and "VUAG" in said, "the line sat out is named"
        assert any("conf8" in one for one in sent), "the leftover's sale was tried"
        assert not [x for x in sent if "VUAG" in x and "conf8" not in x], sent
        assert book.positions(root).get("VUAG") == 1

    me = "test_a_sale_accepted_and_never_filled_twice_never_stops_londons_order_tests"
    here = f"tests/unit/{Path(__file__).name}::{me}"
    named = {fault.number for fault in rehearse.DECEMBER if fault.scene == here}
    assert named == {12}, "the rehearsals' count does not name this scene for fault 12"
