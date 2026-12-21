"""One market's order test never deals in the other market's lines (failure pattern 20)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import test_conformance

from desk import book, book_parts, book_parts2, clearance, conformance, paper
from desk.broker import Broker, Fill
from desk.orders import Order, Sale, Settings


def test_a_run_settles_only_its_own_markets_leftovers_and_the_others_never_bar_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Two shares' lines left by died runs, NVDA in New York and VUSA in London, in the tests'
    one book: at 10:05 in London, New York shut, London's run sells VUSA alone and goes on, NVDA
    named and left; New York's own run, in its hours, sells it."""
    monday, left = date(2026, 12, 14), {"NVDA": 486, "VUSA": 1}
    book._record(
        tmp_path,
        [Fill(s, f"20261211-conf3x0900-{s}", s, n, Decimal(0), monday) for s, n in left.items()],
    )
    sent: list[str] = []

    def send(root: Path, _broker: object, sale: Sale, *_: object) -> SimpleNamespace:
        symbol, shares = sale.line.symbol, sale.quantity
        sent.append(symbol)
        book._record(root, [Fill(f"s{symbol}", sale.order_id, symbol, -shares, Decimal(1), monday)])
        return SimpleNamespace(filled=shares, reason=None)

    monkeypatch.setattr(book, "send", send)
    monkeypatch.setattr(book, "collect", lambda *_, **__: None)
    monkeypatch.setattr(clearance, "check", lambda *_: SimpleNamespace(found=()))
    nobody: Any = None

    def quiet(market: str, hour: int) -> tuple[str, tuple[str, ...], list[str]]:
        now = datetime(2026, 12, 14, hour, 5, tzinfo=UTC)
        door = paper.Door(conformance.CLIENTS[market])
        return conformance._quiet(tmp_path, market, (nobody, paper.Account((), ()), now), door)

    refusal, _, aside = quiet("london", 10)
    assert sent == ["VUSA"], "New York is shut: no sale of its line goes from London's run"
    assert refusal == "", "the other market's leftover never bars this market's run"
    assert any("NVDA" in said and "486" in said for said in aside), "it is named, never hidden"
    refusal, _, aside = quiet("us", 15)
    assert (sent, refusal, aside) == (["VUSA", "NVDA"], "", [])


def test_a_whole_london_run_ends_well_with_new_yorks_leftover_still_in_the_book(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Every step of London's run, the account put back last, beside 486 NVDA a died New York run
    left: each buy goes, no order names NVDA, and the run's one line says it was left. Booked
    at price 0, as a died run's kept fills are: at a real one the open-risk gate counts it."""
    root, name = tmp_path / "conformance", "20261113-conf3us2005-NVDA"
    broker = test_conformance._world(monkeypatch)
    broker._held["NVDA"] = 486
    nvda = paper.Holding("DU1", "NVDA", "STK", "USD", Decimal(486))
    monkeypatch.setattr(paper, "whole", lambda _door: paper.Account((nvda,), ()))
    left = Fill("e1", name, "NVDA", 486, Decimal(0), test_conformance.FRI)
    book._record(root, [left])
    kept = ((f"{name}-stop", Decimal("107.982")), (f"{name}-fx", Decimal("0.778392")))
    book_parts.keep(root / book_parts2.STOPS, [book_parts2.LEVELS, *kept])  # as its buy went
    sent, real = list[str](), book.send

    def send(at: Path, to: Broker, order: Order | Sale, room: Settings) -> book.Sent:
        sent.append(order.order_id)
        return real(at, to, order, room)

    monkeypatch.setattr(book, "send", send)
    good = test_conformance._run(tmp_path, test_conformance.MON, "london")
    said = capsys.readouterr().out
    assert good == 0, said
    assert "Left, on the other market's lines: NVDA: an earlier run's own 486 still held" in said
    assert sent and not [x for x in sent if "NVDA" in x], "no order names New York's line"
    assert book.positions(root) == {"NVDA": 486}
