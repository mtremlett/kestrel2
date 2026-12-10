"""simcity_night: a desk's mornings in SimCity, its stranger drill beside the lines it holds."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_simcity import RATES, ROOM, SHORT

from desk import book, orders, simcity, simcity_night, simcity_world
from desk.broker import Fill
from desk.lines import YARDSTICK
from desk.simcity_census import Census


def test_the_stranger_drill_injects_beside_a_line_the_desk_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R-MONEY-50: the drill drew only lines the desk did not hold, so a stranger's shares never
    sat beside the desk's own, and a desk holding every line stopped on a choice of nothing."""
    monkeypatch.setattr(simcity_world, "FAULTY", 10**9)
    life = simcity._Life(tmp_path, SHORT, ROOM, RATES, 0, Census(simcity.PATH))
    door, on = life.pretend, SHORT[YARDSTICK][40].day
    door.open(on)
    for at, line in enumerate(life.begun(on)):  #: the desk holds 10 of every line, under a stop
        door.place(orders.Order(f"o-{at}", line, 10, Decimal(50), Decimal(1), Decimal(1)))
    rested = door.resting_stops()
    assert {s for s, _ in door.holdings()} == set(rested) == {x.symbol for x in life.begun(on)}
    monkeypatch.setattr(book, "positions", lambda _: dict(door.holdings()))
    found = list[Fill]()  #: the book finds the stranger's shares, then sells them
    monkeypatch.setattr(book, "fills", lambda _: (*found, *door.fills()))

    def sells(_: object) -> SimpleNamespace:
        ((symbol, extra),) = [(s, n - 10) for s, n in door.holdings() if n != 10]
        line, stranger = (
            next(x for x in life.begun(on) if x.symbol == symbol),
            f"{on:%Y%m%d}-stranger-{symbol}",
        )
        found.append(Fill("found", stranger, symbol, extra, Decimal(50), on))
        door.place(orders.Sale(stranger, line, extra))
        return SimpleNamespace(mismatches=())

    monkeypatch.setattr(life, "live", sells)
    simcity_night._behind(life, on)
    assert life.kept == {"a position the desk did not make is sold or named": True}
    assert door.resting_stops() == rested, "the desk's stop no longer rests on its own shares"
