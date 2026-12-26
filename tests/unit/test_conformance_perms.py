"""RB-238: each order-test permutation ends with no order of its own resting."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_conformance import LAST, _market, _plan

from desk import book, conformance
from desk.broker import Fault, Pretend, Report
from desk.lines import LINES
from desk.orders import Order, Sale
from desk.store import Bar

VUAG = next(x for x in LINES if x.symbol == "VUAG")


def test_a_line_halted_mid_run_leaves_no_order_of_the_runs_working(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    run, said = _plan(monkeypatch), dict[str, str]()
    broker = _market(run, VUAG)
    place = broker.place

    def halting(order: Order | Sale) -> Report:  #: the line stops trading just after the first buy
        report = place(order)
        broker.halt("VUAG")
        return report

    monkeypatch.setattr(broker, "place", halting)
    side = conformance.Side(tmp_path, broker, lambda: (), lambda _: None)
    conformance.live(side, run, said.__setitem__)
    assert broker.working() == ()
    assert (broker.holdings(), broker.stops()) == ((("VUAG", 1),), (("VUAG", 1),))
    assert said["the account left as found"].startswith(conformance.FAILED)


def test_a_part_filled_sale_leaves_no_stop_resting_over_no_share(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    run, said, parts = _plan(monkeypatch), dict[str, str](), list[str | None]()
    broker = _market(run, VUAG)
    place = broker.place

    def partly(order: Order | Sale) -> Report:  #: the zoo's sale fills only part of its shares
        if isinstance(order, Sale) and "zoo_" in order.order_id:
            monkeypatch.setitem(broker._faults, "VUAG", Fault.PARTIAL)
            report = place(order)
            parts.append(report.reason)
            return report
        return place(order)

    monkeypatch.setattr(broker, "place", partly)
    side = conformance.Side(tmp_path, broker, lambda: (), lambda _: None)
    conformance.live(side, run, said.__setitem__)
    told = said["the account left as found"]
    assert [p for p in parts if p and " of " in p and " filled" in p], parts  #: it part-filled
    assert (broker.working(), broker.holdings(), broker.stops()) == ((), (), ()), told
    assert "cancelled the zoo's stop over no VUAG share" in told
    assert not told.startswith(conformance.FAILED), told


def test_a_stop_sold_on_its_buys_day_is_booked_and_the_run_goes_on(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    run, said = _plan(monkeypatch), dict[str, str]()
    at = Decimal(LAST["VUAG"][0])
    through = Bar(run.today, at, at, at * Decimal("0.5"), at, 0)  #: falls through any stop today
    fallen = Bar(run.today + timedelta(days=1), at, at, at * Decimal("0.9"), at, 0)
    broker = Pretend({VUAG: (through, fallen)}, {})
    broker.open(run.today)
    side = conformance.Side(tmp_path, broker, lambda: (), lambda _: None)
    conformance.live(side, run, said.__setitem__)
    bought = said["a market buy at the open, its stop resting"]
    assert not bought.startswith(conformance.FAILED), bought
    assert "rate kept" not in bought, bought
    assert (broker.working(), broker.holdings(), broker.stops()) == ((), (), ())
    assert book.positions(tmp_path) == {}
    told = said["the account left as found"]
    assert not told.startswith(conformance.FAILED), told
