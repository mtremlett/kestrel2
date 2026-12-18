"""simcity_faults: the matrix names every class and moment; its twenty-eight built cells (the Friday
blip, 1100-1102, a hang-up after accept or before the send, link news before the send or after a
part fill, 201 after accept, a silent broker at five moments) keep their promises; a planted
resend or kill turns one red."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import suppress
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book
from desk import simcity_faults as faults
from desk.broker import Crash, Disconnected, Fault
from desk.lines import Line
from desk.orders import Order, Settings
from desk.store import Bar

A, MON = Line("A", "LSE", "GBP", 1), date(2025, 11, 10)
BAR = Bar(MON, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1)
ORDER = Order("o-1", A, 10, *map(Decimal, (50, 1, 45)))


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
    assert len(faults.BUILT) == 28 and "28 of 330 cells built" in faults.summary()
    assert f"{len(faults.BUILT)} of {len(faults.CELLS)} cells built" in faults.summary()
    with pytest.raises(NotImplementedError):
        faults.run(("201", "before transmit"), Path(), None, ORDER, None)  # type: ignore[arg-type]


@pytest.mark.parametrize("cell", sorted(faults.BUILT - faults.SILENCES.keys()))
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


def test_a_hang_up_before_the_send_is_built_and_keeps_its_promises(tmp_path: Path) -> None:
    assert faults.PLAYS[("hang-up", "before transmit")] is Fault.DISCONNECT
    _keeps_its_promises_and_a_plant_turns_it_red(("hang-up", "before transmit"), tmp_path)


def test_an_order_the_broker_rejects_after_accepting_it_is_built_and_keeps_its_promises(
    tmp_path: Path,
) -> None:
    assert faults.PLAYS[("201", "after accept")] is Fault.REJECT
    _keeps_its_promises_and_a_plant_turns_it_red(("201", "after accept"), tmp_path)


@pytest.mark.parametrize(
    "moment", [m for _, m in faults.SILENCES if m not in faults.ANSWERED_FIRST]
)
def test_a_broker_silent_around_an_order_leaves_no_share_bare_and_no_buy_twice(
    tmp_path: Path, moment: str
) -> None:
    _silent_leaves_no_share_bare(tmp_path, moment)  #: the order's three moments, its own box


@pytest.mark.parametrize("moment", [m for _, m in faults.SILENCES])
def test_a_broker_silent_at_each_moment_leaves_no_share_bare_and_no_buy_twice(
    tmp_path: Path, moment: str
) -> None:
    _silent_leaves_no_share_bare(tmp_path, moment)


def _swallowing(send: Callable[..., book.Sent]) -> Callable[..., book.Sent]:
    def swallowed(root: Path, broker: object, order: Order, *rest: object) -> book.Sent:
        try:
            return send(root, broker, order, *rest)
        except TimeoutError:  #: the planted fault: the silence told as done
            return book.Sent(order.order_id, 0, None, None)

    return swallowed


def _silent_leaves_no_share_bare(tmp_path: Path, moment: str) -> None:
    cell = ("silent", moment)
    assert cell in faults.BUILT and _run(cell, tmp_path / "ok") == []
    broker = faults.pretend(cell, {A: (BAR,)})
    broker.open(MON)
    broker.stops = lambda: ()  # type: ignore[method-assign]
    bare = faults.run(cell, tmp_path / "bare", broker, ORDER, Settings(Decimal(10_000)))
    assert (faults.PROMISES[4] in bare) == (moment != "before transmit")
    assert isinstance(broker, faults._Silent) and broker.silenced  #: its silence was met
    if moment in faults.ANSWERED_FIRST:  #: the switch stays off: only the look stops a resend
        assert faults.PROMISES[0] in _run(cell, tmp_path / "resend", "resend")
        with pytest.MonkeyPatch.context() as plant:  #: a desk that swallows the silence is red
            plant.setattr(book, "send", _swallowing(book.send))
            assert "the silence was swallowed" in " ".join(_run(cell, tmp_path / "swallow"))
    broker = faults.pretend(cell, {A: (BAR,)})
    broker.open(MON)
    place, crashes = broker.place, [Crash("dead")]  #: the desk dies once, on its buy

    def dies_once(order: Order) -> object:
        if crashes:
            raise crashes.pop()
        return place(order)

    broker.place = dies_once  # type: ignore[method-assign,assignment]
    with pytest.raises(Crash, match="^dead$"):  #: a crash its cell never plays is re-raised
        faults.run(cell, tmp_path / "crash", broker, ORDER, Settings(Decimal(10_000)))


def test_a_world_past_the_unreconciled_day_limit_is_red_by_name() -> None:
    clean = [""] * 95 + ["stop sold"] * 5
    assert faults.unreconciled(clean) is None and faults.unreconciled([]) is None
    tenth = [""] * 9 + ["share gap"]
    red = faults.unreconciled(tenth * 10)
    assert red and red.startswith("RED unreconciled days: 10 of 100") and "share gap 10" in red
