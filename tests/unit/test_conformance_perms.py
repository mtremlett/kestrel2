"""RB-238: each order-test permutation ends with no order of its own resting."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from test_conformance import LAST, _market, _plan

from desk import book, conformance
from desk.broker import Fault, Pretend, Report
from desk.conformance_parts import FIRST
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


def test_a_stop_sold_on_its_buys_day_finds_the_runs_own_rates(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    run, said = _plan(monkeypatch), dict[str, str]()
    at = Decimal(LAST["VUAG"][0])
    broker = Pretend(
        {VUAG: (Bar(run.today, at, at, at / 2, at, 0),)}, {}
    )  #: falls through the stop
    broker.open(run.today)
    side = conformance.Side(tmp_path, broker, lambda: (), lambda _: None)
    conformance._lived(side, run, said.__setitem__, tmp_path / "trades.csv")
    bought = said[FIRST]
    assert not bought.startswith(conformance.FAILED), bought
    assert "rate kept" not in bought, bought
    assert (broker.working(), broker.holdings(), broker.stops()) == ((), (), ())
    assert not {s: n for s, n in book.positions(tmp_path).items() if n}
    left = said["the account left as found"]
    assert not left.startswith(conformance.FAILED), left


@pytest.mark.parametrize("fault", [Fault.STRAND, Fault.CRASH])
def test_a_put_back_sale_lost_as_the_desk_dies_leaves_nothing_working_and_the_book_the_brokers(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: Fault
) -> None:
    run, said = _plan(monkeypatch), dict[str, str]()
    broker = _market(run, VUAG)
    place = broker.place

    def dying(order: Order | Sale) -> Report:  #: the desk dies as the put-back sale goes in
        if isinstance(order, Sale) and "-conf9" in order.order_id:
            monkeypatch.setitem(broker._faults, "VUAG", fault)
        try:
            return place(order)
        finally:
            broker._faults.pop("VUAG", None)

    monkeypatch.setattr(broker, "place", dying)
    side = conformance.Side(tmp_path, broker, lambda: (), lambda _: None)
    conformance.live(side, run, said.__setitem__)
    held = dict(broker.holdings())
    told = said["the account left as found"]
    assert broker.working() == (), told
    assert book.positions(tmp_path) == held, told
    assert dict(broker.stops()) == held, told
    assert told.startswith(conformance.FAILED) or not held, told
