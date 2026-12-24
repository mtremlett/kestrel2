"""simcity_faults: the matrix names every class and moment; its thirty-one built cells (the Friday
blip, 1100-1102, a hang-up after accept or before the send, link news before the send or after a
part fill, 201 after accept or at the stop, a late or unknown cancel, a silent broker) keep their
promises; a planted resend
or kill turns one red."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from contextlib import suppress
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import book
from desk import simcity_faults as faults
from desk.broker import Crash, Disconnected, Fault, Pretend
from desk.lines import Line
from desk.orders import Order, Settings
from desk.placing import Unprotected
from desk.store import Bar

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


def _pretend_pair(cells: Sequence[faults.Cell], archive: Mapping[Line, Sequence[Bar]]) -> Pretend:
    """One pretend broker playing each plain built cell on the archive's line of its place."""
    faulted: dict[str, Fault] = {}
    breaks: set[str] = set()
    for cell, line in zip(cells, archive, strict=True):
        if cell not in faults.PLAYS:
            raise NotImplementedError(f"fault matrix cell {cell} cannot be paired")
        play = faults.PLAYS[cell]
        if play is not None:
            faulted[line.symbol] = play
        if play in (None, Fault.PARTIAL):
            breaks.add(line.symbol)
    return Pretend(archive, faulted, breaks)


def _run_pair(
    cells: Sequence[faults.Cell],
    root: Path,
    broker: Pretend,
    orders: Sequence[Order],
    settings: Settings,
) -> list[str]:
    """Each order sent through its cell's fault in one day; the promises broken, none when kept."""
    broke: list[str] = []
    try:
        for _, order in zip(cells, orders, strict=True):  #: one cell for each order
            played, resumed = faults._steps(root, broker, order, settings)
            broke += faults._kept(root, broker, order, played=played, resumed=resumed)
    except book.Alarm as alarm:
        broke.append(f"{faults.PROMISES[3]}: {alarm}")
    twice = any(broker.submitted().count(o.order_id) > 1 for o in orders)
    return list(dict.fromkeys(broke + [faults.PROMISES[0]] * twice))


def test_two_faults_on_two_lines_in_one_day_buy_each_once_and_keep_every_promise_recut(
    tmp_path: Path,
) -> None:
    first, second = Line("A", "LSE", "GBP", 1), Line("B", "LSE", "GBP", 1)
    day = date(2025, 11, 10)
    bar = Bar(day, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1)
    archive = {first: (bar,), second: (bar,)}
    cells = (("1100", "after accept"), ("1100", "before transmit"))
    prices = tuple(map(Decimal, (50, 1, 45)))
    orders = (Order("o-a", first, 10, *prices), Order("o-b", second, 10, *prices))

    def lived(root: Path, plant: bool) -> tuple[list[str], Pretend]:
        broker: Any = _pretend_pair(cells, archive)
        broker.open(day)
        if plant:
            broker.report = lambda _: None
        broke = _run_pair(cells, root, broker, orders, Settings(Decimal(10_000)))
        return broke, broker

    broke, broker = lived(tmp_path / "ok", False)
    assert broke == []
    assert [broker.submitted().count(o.order_id) for o in orders] == [1, 1]
    resent, _ = lived(tmp_path / "resend", True)
    assert faults.PROMISES[0] in resent
