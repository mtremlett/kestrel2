"""simcity_world: no order's fault, price or rate brings shares, so none explains shares nobody
planted (root-blocker row 1272)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest
from test_simcity import RATES, SHORT, WIDE

from desk import simcity, simcity_world
from desk.broker import Fault, Report
from desk.incidents.hole import HOLE, hole
from desk.incidents.one_line_prices import ONE_LINE, _no_rate
from desk.orders import Order, Sale
from desk.simcity_census import Census
from desk.simcity_mishaps import _gapped

Happen = Callable[[simcity._Life, date], object]
AT = 29  #: the day lived, by its place among the world's: the desk holds lines and buys BOUGHT
BOUGHT, FREE, DOLLAR = "L07", "L06", "L20"  #: FREE and DOLLAR: lines the desk does not hold
OTHER = "ZZZZ"  #: a name in no line of the desk's: its shares are never taken into the book


def _told(
    root: Path, scenario: str, happen: Happen, stray: str = "", late: bool = False
) -> tuple[bool, set[str]]:
    """A world lived to the day, then the day whole. Five shares nobody planted come to `stray` in
    the night before it, or, late, just after its first order. Whether the night is told of a day
    nobody planted, and the lines that differ."""
    root.mkdir()
    life = simcity._Life(root, SHORT, WIDE, RATES, 0, Census(simcity.PATH))
    door, days = life.pretend, [day for _, day, _ in simcity._sessions(life)]
    for on in days[:AT]:
        simcity_world.morning(life, on)
        life.live(on)
    assert not any(r.mismatches for r in life.records), "the scene is another: a day apart before"
    place, came = door.place, list[str]()

    def then(order: Order | Sale) -> Report:
        try:
            return place(order)
        finally:
            if not came:
                came.append(stray)
                door.inject(stray, 5)

    if stray and not late:
        door.inject(stray, 5)
    simcity_world.morning(life, days[AT])
    life.census.now(scenario)
    with pytest.MonkeyPatch.context() as patch:
        if late:
            patch.setattr(door, "place", then)
        happen(life, days[AT])
    life.census.now(None)
    assert bool(came) == late, "the scene is another: no order that day"
    apart = {m.partition(":")[0] for m in life.records[-1].mismatches}
    account = simcity.Account(0, tuple(life.records), tuple(life.caused))
    return simcity.NO_FAULT in simcity._rows([account], {}), apart


def _behind(*names: str) -> Happen:
    """The scenario puts shares on each name, and the bought line's order is rejected."""

    def happen(life: simcity._Life, on: date) -> None:
        for name in names:
            life.pretend.inject(name, 7)
        life.pretend.plant([BOUGHT], Fault.REJECT)
        life.live(on)
        assert life.pretend.met[Fault.REJECT], "the scene is another: no order met the fault"

    return happen


def test_simcity_world_never_lays_shares_nobody_planted_to_a_fault_a_price_or_a_rate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(simcity_world, "FAULTY", 10**9)  #: no random fault

    #: the true excuses: the scenario's own shares, taken into the book or not, and a day of no bar
    #: or no rate on which the book and the broker hold the same shares
    true = {
        "its shares, adopted": (simcity.BEHIND, _behind(BOUGHT)),
        "its shares, one line adopted": (simcity.BEHIND, _behind(BOUGHT, OTHER)),
        "no bar": (HOLE, hole),
        "no rate": (ONE_LINE, _no_rate),
    }
    for name, (scenario, happen) in true.items():
        nobodys, apart = _told(tmp_path / name, scenario, happen)
        assert apart, f"{name}: the scene is another: no line differs"
        assert not nobodys, f"{name}: a planted difference is told as nobody's: {sorted(apart)}"

    excused = []
    for name, stray, late, scenario, happen in (
        ("a rejected order alone", BOUGHT, False, simcity.DAY, _behind()),
        ("a rejected order beside another line", BOUGHT, False, simcity.BEHIND, _behind(OTHER)),
        ("the lows, adopted", FREE, False, simcity.GAPPED, _gapped),
        ("the lows, in the day", FREE, True, simcity.GAPPED, _gapped),
        ("no rate, in the day", DOLLAR, True, ONE_LINE, _no_rate),
    ):
        nobodys, apart = _told(tmp_path / name, scenario, happen, stray, late)
        assert stray in apart, f"{name}: the scene is another: {sorted(apart)}"
        excused += [] if nobodys else [name]
    assert not excused, f"five shares nobody planted were excused on: {'; '.join(excused)}"
