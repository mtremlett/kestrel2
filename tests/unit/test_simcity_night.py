"""simcity_night: a desk's mornings in SimCity, its stranger drill beside the lines it holds."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_simcity import NOW, RATES, ROOM, SHORT

from desk import book, orders, simcity, simcity_night, simcity_world
from desk.broker import Fill
from desk.day_parts import Clause, Record
from desk.lines import YARDSTICK
from desk.orders import Charges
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


def _drilled(
    profit: Decimal | None = Decimal(1),
    mismatches: tuple[str, ...] = (),
    halted: tuple[datetime, ...] = (),
    stopped: int | None = 0,
) -> Clause:
    """The one clause a day lacks when a drill does its mishap to an otherwise clean day."""
    costs, nil = Charges(*(Decimal(0),) * 5), Decimal(0)
    day = Record(date(2025, 1, 6), profit, costs, nil, mismatches, nil, 0, halted, stopped)
    (lacking,) = set(Clause) - day.clauses
    return lacking


def test_a_clean_week_holds_every_first_light_clause_and_each_drill_turns_exactly_its_own_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """TST-22: the night names, per world and day, the clauses of a clean day that held; a drill
    that breaks the book, calls a halt, sends nothing or has the switch stop an order turns one."""
    assert _drilled(profit=None, mismatches=("X",)) is Clause.BOOK
    assert _drilled(halted=(datetime(2025, 1, 6, 8, tzinfo=UTC),)) is Clause.HALT
    assert _drilled(stopped=None) is Clause.SENT
    assert _drilled(stopped=2) is Clause.UNSTOPPED
    monkeypatch.setattr(simcity_world, "FAULTY", 10**9)
    monkeypatch.setattr(simcity, "EVENTFUL", 10**9)  #: a clean week: nothing done to the desk
    night = simcity.run(tmp_path, SHORT, ROOM, RATES, NOW, (3,))
    assert sum(map(len, night.weeks.values())) == night.days and set(night.weeks) == {3}
    assert not any(night.lapsed().values())
