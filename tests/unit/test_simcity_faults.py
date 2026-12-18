"""simcity_faults: the matrix names every class and moment; its thirty-one built cells (the Friday
blip, 1100-1102, a hang-up after accept or before the send, link news before the send or after a
part fill, 201 after accept or at the stop, a late or unknown cancel, a silent broker) keep their
promises; a planted resend
or kill turns one red."""

from __future__ import annotations

import sys
from contextlib import suppress
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import simcity, simcity_checks
from desk import simcity_faults as faults
from desk.broker import Crash, Disconnected, Fault, Pretend
from desk.lines import YARDSTICK, Line
from desk.orders import Order, Settings
from desk.placing import Unprotected
from desk.simcity_census import Census
from desk.store import Bar

sys.path.insert(0, str(Path(__file__).parents[1] / "scenes"))  #: the scenes' rehearsal data
from rehearsal import CLEAN, LINES  # noqa: E402  the path above comes first

MARKET = {**CLEAN, YARDSTICK: CLEAN[LINES[1]]}  #: the yardstick among its lines, as the scenes'
RATES = {"GBP": Decimal(1), "USD": Decimal("0.79")}
A, MON = Line("A", "LSE", "GBP", 1), date(2025, 11, 10)
BAR = Bar(MON, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1)
ORDER = Order("o-1", A, 10, *map(Decimal, (50, 1, 45)))
RESTING = ("silent", "while resting the stop")


def _run(cell: faults.Cell, root: Path, plant: str = "") -> list[str]:
    broker = faults.pretend(cell, {A: (BAR,)})
    broker.open(MON)
    if plant == "resend":
        broker.report = lambda _: None  # type: ignore[method-assign,assignment]
    if plant == "kill":
        place = broker.place

        def boom(order: Order) -> object:
            with suppress(Crash, Disconnected):
                place(order)
            with suppress(Disconnected):  #: the kill is pulled once the link is back
                broker.report(order.order_id)
            raise RuntimeError("2157")

        broker.place = boom  # type: ignore[method-assign,assignment]
    return faults.run(cell, root, broker, ORDER, Settings(Decimal(10_000)))


def _keeps_its_promises_and_a_plant_turns_it_red(cell: faults.Cell, tmp_path: Path) -> None:
    assert _run(cell, tmp_path / "ok") == []
    assert faults.PROMISES[0] in _run(cell, tmp_path / "resend", "resend")
    assert faults.PROMISES[3] in _run(cell, tmp_path / "kill", "kill")[0]


def test_the_table_names_every_class_and_moment_and_counts_what_is_not_built() -> None:
    for name in ("1100", "1101", "1102", "2110", "2103", "2157", "2158", "201", "202", "10147"):
        assert name in faults.CLASSES
    assert {"100", "162", "hang-up"} <= set(faults.CLASSES) and len(faults.MOMENTS) == 5
    assert len(faults.CELLS) == len(faults.CLASSES) * 5 and set(faults.BUILT) <= set(faults.CELLS)
    assert len(faults.BUILT) == 31 and "31 of 330 cells built" in faults.summary()
    assert f"{len(faults.BUILT)} of {len(faults.CELLS)} cells built" in faults.summary()
    with pytest.raises(NotImplementedError):
        faults.run(("201", "before transmit"), Path(), None, ORDER, None)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "cell",
    sorted(
        faults.BUILT - faults.SILENCES.keys() - faults.LATE_CANCELS.keys() - {faults.REFUSED_STOP}
    ),
)
def test_a_built_cell_keeps_its_promises_and_a_planted_resend_or_kill_turns_it_red(
    tmp_path: Path, cell: faults.Cell
) -> None:
    _keeps_its_promises_and_a_plant_turns_it_red(cell, tmp_path)


@pytest.mark.parametrize("link", ["1100", "1101", "1102", "2110", "2157"])
def test_link_news_before_the_send_is_built_for_every_link_class_and_keeps_its_promises(
    tmp_path: Path, link: str
) -> None:
    assert faults.PLAYS[(link, "before transmit")] is Fault.DISCONNECT
    _keeps_its_promises_and_a_plant_turns_it_red((link, "before transmit"), tmp_path)


@pytest.mark.parametrize("link", ["1100", "1101", "1102", "2110", "2157"])
def test_link_news_after_a_part_fill_is_built_for_every_link_class_and_keeps_its_promises(
    tmp_path: Path, link: str
) -> None:
    assert faults.PLAYS[(link, "after a part fill")] is Fault.PARTIAL
    broker = faults.pretend((link, "after a part fill"), {A: (BAR,)})
    broker.open(MON)
    with pytest.raises(Disconnected):  #: half the buy filled, then the link broke
        broker.place(ORDER)
    assert [f.quantity for f in broker.fills()] == [ORDER.quantity // 2]
    _keeps_its_promises_and_a_plant_turns_it_red((link, "after a part fill"), tmp_path)


@pytest.mark.parametrize("link", ["1100", "1101", "1102", "2110", "2157"])
def test_link_news_during_recovery_is_built_for_every_link_class_and_keeps_its_promises(
    tmp_path: Path, link: str
) -> None:
    cell = (link, "during recovery")
    assert faults.PLAYS[cell] is Fault.RESTART
    _keeps_its_promises_and_a_plant_turns_it_red(cell, tmp_path)


@pytest.mark.parametrize("cell", sorted(faults.LATE_CANCELS))
def test_a_lost_link_and_a_late_cancel_never_buy_twice(tmp_path: Path, cell: faults.Cell) -> None:
    """The desk dies with its buy working; the cancel at its restart is answered late (202) or
    refused for an order the broker no longer knows (10147): bought once, no share bare."""
    broker = faults.pretend(cell, {A: (BAR,)})
    broker.open(MON)
    assert faults.run(cell, tmp_path / "ok", broker, ORDER, Settings(Decimal(10_000))) == []
    assert broker.played and broker.submitted().count(ORDER.order_id) == 1  # type: ignore[attr-defined]
    assert faults.PROMISES[0] in _run(cell, tmp_path / "resend", "resend")


def test_a_hang_up_before_the_send_is_built_and_keeps_its_promises(tmp_path: Path) -> None:
    assert faults.PLAYS[("hang-up", "before transmit")] is Fault.DISCONNECT
    _keeps_its_promises_and_a_plant_turns_it_red(("hang-up", "before transmit"), tmp_path)


def test_an_order_the_broker_rejects_after_accepting_it_is_built_and_keeps_its_promises(
    tmp_path: Path,
) -> None:
    assert faults.PLAYS[("201", "after accept")] is Fault.REJECT
    _keeps_its_promises_and_a_plant_turns_it_red(("201", "after accept"), tmp_path)


@pytest.mark.parametrize("moment", sorted(m for _, m in faults.SILENCES if m != RESTING[1]))
def test_a_broker_silent_around_an_order_leaves_no_share_bare_and_no_buy_twice(
    tmp_path: Path, moment: str
) -> None:
    cell = ("silent", moment)
    assert cell in faults.BUILT and _run(cell, tmp_path / "ok") == []
    broker = faults.pretend(cell, {A: (BAR,)})
    broker.open(MON)
    broker.stops = lambda: ()  # type: ignore[method-assign]
    bare = faults.run(cell, tmp_path / "bare", broker, ORDER, Settings(Decimal(10_000)))
    assert (faults.PROMISES[4] in bare) == (moment != "before transmit")


def test_a_broker_silent_at_each_moment_leaves_no_share_bare_and_no_buy_twice(
    tmp_path: Path,
) -> None:
    assert {("silent", m) for m in faults.MOMENTS} <= faults.BUILT
    broker = faults.pretend(faults.RECOVERY, {A: (BAR,)})
    broker.open(MON)  #: the restart's silence is played, and the held buy never sent again
    assert faults.run(faults.RECOVERY, tmp_path, broker, ORDER, Settings(Decimal(10_000))) == []
    assert broker.silenced and broker.submitted().count(ORDER.order_id) == 1  # type: ignore[attr-defined]
    assert faults.PROMISES[0] in _run(faults.RECOVERY, tmp_path / "re", "resend")


def test_a_broker_silent_while_a_stop_rests_leaves_no_share_bare_and_no_buy_twice(
    tmp_path: Path,
) -> None:
    planted = {"": None, "bare": faults.PROMISES[4], "resend": faults.PROMISES[0]}
    for plant, promise in planted.items():
        broker = faults.pretend(RESTING, {A: (BAR,)})
        broker.open(MON)

        def bare(order: Order, broker: Pretend = broker, place: Any = broker.place) -> object:
            try:
                return place(order)
            except TimeoutError:  #: the silence takes the resting stop with it
                broker.cancel_stop(A.symbol)
                raise

        def lost(i: str, report: Any = broker.report) -> object:  #: the first buy, no longer found
            return None if i == ORDER.order_id else report(i)

        if plant == "bare":
            broker.place = bare  # type: ignore[method-assign,assignment]
        if plant == "resend":
            broker.report = lost  # type: ignore[method-assign,assignment]
        broke = faults.run(RESTING, tmp_path / plant, broker, ORDER, Settings(Decimal(10_000)))
        assert broker.silenced and dict(broker.holdings())  # type: ignore[attr-defined]
        assert broke == [] if promise is None else promise in broke


def test_a_refused_stop_is_never_left_unsaid(tmp_path: Path) -> None:
    """201 as the stop rests: the buy filled, its stop refused. The desk halts buying and tells him,
    the switch off; a refusal the desk never hears, or one that pulls the switch, is red."""
    planted = {"": None, "unsaid": faults.PROMISES[4], "kill": faults.PROMISES[3]}
    for plant, promise in planted.items():
        broker = faults.pretend(faults.REFUSED_STOP, {A: (BAR,)})
        broker.open(MON)

        def refused(
            order: Order, broker: Pretend = broker, place: Any = broker.place, plant: str = plant
        ) -> object:
            try:
                return place(order)
            except Unprotected:
                if plant == "kill":
                    raise RuntimeError("2157") from None
                return broker.report(order.order_id)  #: the refusal never reaches the desk

        if plant:
            broker.place = refused  # type: ignore[method-assign,assignment]
        settings = Settings(Decimal(10_000))
        broke = faults.run(faults.REFUSED_STOP, tmp_path / plant, broker, ORDER, settings)
        assert dict(broker.holdings()) and not dict(broker.stops())
        assert broke == [] if promise is None else any(b.startswith(promise) for b in broke), broke


def test_a_world_past_the_unreconciled_day_limit_is_red_by_name() -> None:
    clean = [""] * 95 + ["stop sold"] * 5
    assert faults.unreconciled(clean) is None and faults.unreconciled([]) is None
    tenth = [""] * 9 + ["share gap"]
    red = faults.unreconciled(tenth * 10)
    assert red and red.startswith("RED unreconciled days: 10 of 100") and "share gap 10" in red


def _gap_day(root: Path, seed: int, planted: str = "") -> simcity._Life:
    life = simcity._Life(
        root, MARKET, Settings(Decimal(10_000)), RATES, seed, Census(simcity.PATH), planted
    )
    days = sorted({b.day for bs in life.market.values() for b in bs if b.day > life.began})
    for day in days:  #: lived plain until a stop rests on a line that trades
        life.pretend.open(day)
        if simcity_checks._trading(life.pretend.resting_stops(), life.market, day):
            break
        life.live(day)
    assert simcity_checks._through(life, day), "no stop to gap through"
    return life


def test_two_faults_and_a_gap_in_one_day_keep_every_promise(tmp_path: Path) -> None:
    """A day with a gap through a stop also leaves two faults waiting, drawn by its seed: the
    promises hold, the same seed plays the same day, and a broken one is judged on that seed."""
    life = _gap_day(tmp_path / "a", 7)
    assert len(life.pretend.planted) == 2 and len({s for s, _ in life.pretend.planted}) == 2
    assert all(life.kept.values()) and life.kept, life.kept
    again = _gap_day(tmp_path / "b", 7)
    assert again.pretend.planted == life.pretend.planted and again.records == life.records
    broken = _gap_day(tmp_path / "c", 7, simcity_checks.SELLS_AT_OPEN)
    assert not broken.kept[simcity_checks.SELLS_AT_OPEN] and broken.seed == 7
