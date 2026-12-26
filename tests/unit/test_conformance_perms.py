"""RB-238: each order-test permutation ends with no order of its own resting."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_conformance import _market, _plan

from desk import conformance
from desk.broker import Report
from desk.lines import LINES
from desk.orders import Order, Sale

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
