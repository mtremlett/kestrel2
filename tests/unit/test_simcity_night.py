"""simcity_night: a desk's mornings in SimCity, its stranger drill beside the lines it holds."""

from __future__ import annotations

import pickle
from contextlib import suppress
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from test_simcity import NOW, RATES, ROOM, SHORT

from desk import book, intraday, orders, simcity, simcity_night, simcity_world
from desk.broker import Fill
from desk.day_parts import Clause, Record
from desk.lines import YARDSTICK
from desk.orders import Charges, Order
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


def _past(rows: dict[str, int], verdict: str | None = "GREEN") -> simcity_night.Past:
    return simcity_night.Past("2025-01-06", 20, verdict, rows)


def test_a_finding_that_is_new_or_doubled_since_last_night_turns_the_night_red_by_name(
    tmp_path: Path,
) -> None:
    """His 13 Dec: each finding is a row beside last night's; new or doubled is red by name, an
    unchanged night is green, a night with no verdict is red, and a day with no fault is a row."""
    row = simcity_night.Finding
    last = [_past({"promise: P": 4, "book not the broker's, DUPLICATE": 10})]
    same = {"promise: P": row(4, 1), "book not the broker's, DUPLICATE": row(10, 2)}
    assert simcity_night.alarms(same, 20, last) == ()
    assert simcity_night.alarms(same, 20, []) == (), "no night before: nothing to be worse than"
    worse = {**same, "promise: P": row(8, 3), simcity.NO_FAULT: row(2, 5)}
    assert simcity_night.alarms(worse, 20, last) == (
        "DOUBLED: promise: P (was 4, now 8, first world 3)",
        f"NEW: {simcity.NO_FAULT} (2, first world 5)",
    )
    assert simcity_night.alarms(same, 100, last) == (), "a night of other size is not compared"
    (said,) = simcity_night.alarms(same, 20, [*last, _past({}, None)])
    assert "ended with no verdict" in said
    simcity_night.keep(tmp_path, last)
    assert simcity_night.past(tmp_path) == last
    assert simcity_night.past(tmp_path / "none") == []


def test_a_day_left_apart_by_an_earlier_fault_is_named_with_it_and_a_drift_with_no_fault_is_red() -> (  # noqa: E501 - the check name is fixed
    None
):
    """15 Dec: days the book stays apart after a planted fault carry its name; a drift has none."""
    apart, alike = SimpleNamespace(profit=None), SimpleNamespace(profit=Decimal(1))
    one = SimpleNamespace(seed=1, owing=(), left=(), stopped="")
    one.records, one.caused = (
        [alike, apart, apart, apart, alike],
        ["", "DISCONNECT", "", simcity.DAY, ""],
    )
    two = SimpleNamespace(seed=2, owing=(), left=(), stopped="")
    two.records, two.caused = [alike, apart, alike], ["", "", ""]
    rows = simcity._rows(cast("list[simcity.Account]", [one, two]), {})
    assert rows["book not the broker's, DISCONNECT"].count == 3
    assert rows[simcity.NO_FAULT] == simcity_night.Finding(1, 2)


def test_conformance_runs_back_to_back_each_begin_on_a_quiet_account_and_a_left_order_breaks_the_promise(  # noqa: E501 - the check name is fixed
    tmp_path: Path,
) -> None:
    """3-17 Dec: a timeout left the switch on and orders left behind barred 190 runs. Five runs, a
    silent place drawn into the second: each begins quiet; a planted leftover breaks it."""
    day = SHORT[YARDSTICK][40].day
    archive = {YARDSTICK: SHORT[YARDSTICK]}
    assert simcity_night.back_to_back(tmp_path / "ok", day, archive, 2) == []
    (unplayed,) = simcity_night.back_to_back(tmp_path / "none", day, archive, 9)
    assert unplayed == "the silence drawn into run 9 was not played"
    plant = lambda run, broker: broker.inject(YARDSTICK.symbol, 5) if run == 3 else None  # noqa: E731
    broke, *_ = simcity_night.back_to_back(tmp_path / "left", day, archive, 2, plant)
    assert broke.startswith("run 4 would begin on")


def test_a_silent_place_the_desk_never_hears_is_a_broken_promise(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review of #5832: a desk that ignores the silence on the drawn order and its sale, and
    sends every other as it does, leaves its book unlike the broker's from that run on."""
    day, archive, real = SHORT[YARDSTICK][40].day, {YARDSTICK: SHORT[YARDSTICK]}, book.send

    def deaf(root: Path, broker: Any, order: Order, room: Any, **kw: Any) -> Any:
        if order.order_id not in ("c2", "s2"):
            return real(root, broker, order, room, **kw)
        with suppress(TimeoutError):
            broker.place(order)
        return None

    monkeypatch.setattr(book, "send", deaf)
    broke = simcity_night.back_to_back(tmp_path, day, archive, 2)
    assert broke and broke[0].startswith("run 2's answer was never heard")


def test_the_load_drill_asks_every_daily_zoo_rule_of_every_line_through_late_fills(
    tmp_path: Path,
) -> None:
    """Every line's first order is answered late; a planted order that never fills is named."""
    drill = simcity.load_drill(tmp_path / "kept", SHORT, ROOM, RATES)
    assert set(drill.rules) >= set(intraday.ZOO_DAILY)
    assert set(drill.lines) == {line.symbol for line in SHORT}
    assert drill.late > 0, "no order was ever answered late"
    assert drill.broken == (), drill.broken
    planted = simcity.load_drill(tmp_path / "planted", SHORT, ROOM, RATES, planted=True)
    assert planted.broken, "an order that never fills was not named"


def test_one_world_is_lived_from_its_seed_alone_and_hands_back_an_account_that_crosses_processes(
    tmp_path: Path,
) -> None:
    """The first half of money-simcity-worlds-across-cores: the 19 Dec deep night of forty worlds
    ran out of time, every world lived in one process on one census. A world lived alone, from its
    seed, gives back a plain account of itself that a pickle carries whole, and the night made of
    those accounts is the night the one command makes."""
    from desk.simcity import Account, live_world, night  # noqa: PLC0415 - the card's own

    whole = simcity.run(tmp_path / "whole", SHORT, ROOM, RATES, NOW, worlds=(0, 1))
    accounts = [live_world(tmp_path / "apart" / str(s), SHORT, ROOM, RATES, s) for s in (0, 1)]
    crossed = [pickle.loads(pickle.dumps(a)) for a in accounts]  # noqa: S301 - our own bytes
    assert all(isinstance(a, Account) for a in crossed) and crossed == accounts
    assert night(NOW, crossed, SHORT) == replace(whole, alarms=())


def test_the_nights_worlds_are_lived_by_spawned_processes_across_cores_and_give_the_same_night(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The 19 Dec deep night of forty worlds ran out of its time, lived one after another in one
    process. Given cores, the worlds are lived in a pool started the one way on every machine
    (spawn, pattern 5), and the night is the night lived one by one."""
    import concurrent.futures as futures  # noqa: PLC0415 - the pool the command must open

    opened: list[str] = []
    real = futures.ProcessPoolExecutor.__init__

    def spy(self: futures.ProcessPoolExecutor, *args: Any, **kwargs: Any) -> None:
        context = kwargs.get("mp_context")
        opened.append("none" if context is None else context.get_start_method())
        real(self, *args, **kwargs)

    monkeypatch.setattr(futures.ProcessPoolExecutor, "__init__", spy)
    alone = simcity.run(tmp_path / "alone", SHORT, ROOM, RATES, NOW, worlds=(0, 1), cores=1)
    assert opened == []  #: one core lives the worlds here, as before
    apart = simcity.run(tmp_path / "apart", SHORT, ROOM, RATES, NOW, worlds=(0, 1), cores=2)
    assert opened == ["spawn"] and apart == alone
