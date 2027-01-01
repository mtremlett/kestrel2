"""simcity_world: a day the book is not the broker's is laid to the fault its own line met."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_simcity import RATES, ROOM, SHORT

from desk import simcity, simcity_world
from desk.broker import Fault, Report
from desk.orders import Order, Sale
from desk.simcity_census import Census

STRAY = "L02"  #: a line the desk sends no order for on the day


def _cause(root: Path, scenario: str, fault: Fault | None, monkeypatch: pytest.MonkeyPatch) -> str:
    """A day the desk buys on, lived whole: its order meets the fault, and five shares nobody
    bought come to STRAY just after it. The cause kept for that day."""
    root.mkdir()
    life = simcity._Life(root, SHORT, ROOM, RATES, 0, Census(simcity.PATH))
    on, door = [day for _, day, _ in simcity._sessions(life)][29], life.pretend
    sent = type(door).place

    def place(order: Order | Sale) -> Report:
        try:
            return sent(door, order)
        finally:
            if STRAY not in dict(door.holdings()):
                door.inject(STRAY, 5)

    monkeypatch.setattr(door, "place", place)
    door.open(on)
    life.census.now(scenario)
    door.plant([x.symbol for x in life.market], fault)
    life.live(on)
    apart = {m.partition(":")[0] for m in life.records[-1].mismatches}
    assert apart == {STRAY}, "the scene is another: the book differs on other lines"
    assert fault is None or door.met[fault], "no order met the fault"
    assert not any(STRAY in order_id for order_id in door.submitted()), "its line had an order"
    return life.caused[-1]


def test_a_fault_on_one_line_never_explains_a_book_that_differs_on_another(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Deep night of 31 Dec 2026: world 53's stop cancelled by hand on VUSA was told as PARTIAL,
    for a part fill on another line; a book wrong for no reason would have been excused so too."""
    monkeypatch.setattr(simcity_world, "FAULTY", 10**9)  #: no random fault
    quiet = _cause(tmp_path / "quiet", simcity.DAY, None, monkeypatch)
    assert quiet == simcity.DAY, "the control: no fault met, so the day is nobody's"
    told = {
        (scenario, fault.name): _cause(tmp_path / f"{n}{fault.name}", scenario, fault, monkeypatch)
        for n, scenario in enumerate((simcity.DAY, simcity.BEHIND))
        for fault in (Fault.REJECT, Fault.PARTIAL)
    }
    assert set(told.values()) == {simcity.DAY}, "no scenario touched the line: it is nobody's"
