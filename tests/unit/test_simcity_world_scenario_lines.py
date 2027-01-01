"""simcity_world: a scenario explains a book that differs only on the lines it touched, and a fault
only a difference it can make (root-blocker row 1272)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from test_simcity import RATES, ROOM, SHORT

from desk import simcity, simcity_world
from desk.broker import Fault, Report
from desk.orders import Order, Sale
from desk.simcity_census import Census

TOUCHED, STRAY = "L01", "L02"  #: the line a scenario touches, and one it does not
OWN = "its order's"  #: shares nobody bought come on the line the order was for


def _lived(
    root: Path,
    monkeypatch: pytest.MonkeyPatch,
    scenario: str,
    touch: Callable[[simcity._Life], object],
    stray: str = "",
    fault: Fault | None = None,
) -> tuple[str, set[str], bool]:
    """A day the desk buys on, lived whole after the scenario's touch, its first order meeting the
    fault and five shares nobody bought coming to `stray` just after it. The cause kept, the
    lines that differ, and whether the night tells the day as one nobody planted."""
    root.mkdir()
    life = simcity._Life(root, SHORT, ROOM, RATES, 0, Census(simcity.PATH))
    on, door = [day for _, day, _ in simcity._sessions(life)][29], life.pretend
    sent, done = type(door).place, list[str]()

    def place(order: Order | Sale) -> Report:
        try:
            return sent(door, order)
        finally:
            line = order.line.symbol if stray == OWN else stray
            if stray and not done and isinstance(order, Order):
                done.append(line)
                door.inject(line, 5)

    monkeypatch.setattr(door, "place", place)
    life.census.now(simcity.DAY)
    simcity_world.morning(life, on)
    life.census.now(scenario)
    touch(life)
    door.plant([x.symbol for x in life.market if x.symbol != TOUCHED], fault)
    life.live(on)
    life.census.now(None)
    assert bool(stray) == bool(done), "the scene is another: no order, so no stray shares"
    assert fault is None or door.met[fault], "no order met the fault"
    apart = {m.partition(":")[0] for m in life.records[-1].mismatches}
    account = simcity.Account(0, tuple(life.records), tuple(life.caused))
    return life.caused[-1], apart, simcity.NO_FAULT in simcity._rows([account], {})


def test_simcity_world_lays_a_difference_to_a_scenario_only_on_the_lines_it_touched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(simcity_world, "FAULTY", 10**9)  #: no random fault

    def behind(life: simcity._Life) -> None:
        life.pretend.inject(TOUCHED, 21)

    def nothing(_: simcity._Life) -> None:
        """A scenario that touched no line."""

    #: the control: the shares the scenario put there are the scenario's
    its = _lived(tmp_path / "its own", monkeypatch, simcity.BEHIND, behind)
    assert its == (simcity.BEHIND, {TOUCHED}, False)

    #: five more on a line it never touched are nobody's, and the night is red
    both = _lived(tmp_path / "beside", monkeypatch, simcity.BEHIND, behind, STRAY)
    assert both[1] == {TOUCHED, STRAY}, both
    assert both[2], f"shares nobody planted on {STRAY} were laid to: {both[0]}"
    alone = _lived(tmp_path / "alone", monkeypatch, simcity.BEHIND, nothing, STRAY)
    assert alone[1] == {STRAY}, alone
    assert alone[2], f"shares on a line no scenario touched were laid to: {alone[0]}"

    #: an order's own fault adds no shares: five on that very line are nobody's
    for fault in (Fault.REJECT, Fault.PARTIAL, Fault.CRASH):
        for scenario in (simcity.DAY, simcity.BEHIND):
            root = tmp_path / f"{fault.name} {scenario[:5]}"
            own = _lived(root, monkeypatch, scenario, nothing, OWN, fault)
            assert len(own[1]) == 1, own
            assert own[2], f"{fault.name}: five shares nobody bought were laid to: {own[0]}"
