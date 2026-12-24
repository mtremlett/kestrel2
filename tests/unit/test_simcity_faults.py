"""simcity_faults: the matrix names every class and moment; its thirty-one built cells (the Friday
blip, 1100-1102, a hang-up after accept or before the send, link news before the send or after a
part fill, 201 after accept or at the stop, a late or unknown cancel, a silent broker) keep their
promises; a planted resend
or kill turns one red."""

from __future__ import annotations

import importlib.util
from collections import Counter
from collections.abc import Mapping, Sequence
from contextlib import suppress
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import book, halt
from desk.broker import Crash, Disconnected, Fault, Pretend, Report
from desk.halt import Blocker, Stopped
from desk.lines import Line
from desk.orders import Order, Sale, Settings
from desk.paper import LINK
from desk.placing import NotCancelled, Unprotected
from desk.store import Bar

CLASSES = (
    "1100", "1101", "1102", *(str(n) for n in range(2103, 2159)),  # fmt: skip
    "201", "202", "10147", "100", "162", "hang-up", "silent",
)  # fmt: skip
MOMENTS = (
    "before transmit", "after accept", "after a part fill", "while resting the stop",
    "during recovery",
)  # fmt: skip
PROMISES = (
    "no order sent twice",
    "the book equals the broker after the next step",
    "trading resumes without the operator",
    "the kill switch only for a true unknown",
    "no share held without its stop",
)
UNRECONCILED_LIMIT = Decimal(
    "0.05"
)  #: of a world's lived days, the share that may end unlike the broker
Cell = tuple[str, str]
CELLS: tuple[Cell, ...] = tuple((c, m) for c in CLASSES for m in MOMENTS)
#: the built cells, and how the pretend broker plays each (the one send path runs them all):
#: None, the link breaks after the broker filled the buy (Pretend link_breaks); a Fault, played
#: on the line's first order (DISCONNECT: never received; CRASH: the desk hangs up with the
#: broker holding it; REJECT: 201, refused after it was accepted; PARTIAL: half the buy filled,
#: then the link breaks; RESTART: CRASH, then the link breaks at the first call after the
#: restart). Each link message (paper.LINK) plays at four moments, the hang-up at two.
PLAYS: dict[Cell, Fault | None] = {
    **{(c, "before transmit"): Fault.DISCONNECT for c in sorted({*LINK, "hang-up"})},
    **{(c, "after accept"): None for c in sorted(LINK)},
    **{(c, "after a part fill"): Fault.PARTIAL for c in sorted(LINK)},
    **{(c, "during recovery"): Fault.RESTART for c in sorted(LINK)},
    ("hang-up", "after accept"): Fault.CRASH,
    ("201", "after accept"): Fault.REJECT,
}
#: The silent broker gives no end to its answer (TimeoutError) at all five moments: the fault it
#: plays on the first order and whether the broker had the order when it fell silent. While the
#: stop rests, the buy is answered and its stop rests; the line's next buy meets the silence.
#: During recovery, the desk dies with the broker holding the buy; its restart meets the silence.
RESTING: Cell = ("silent", "while resting the stop")
RECOVERY: Cell = ("silent", "during recovery")
SILENCES: dict[Cell, tuple[Fault | None, bool]] = {
    ("silent", "before transmit"): (None, False),
    ("silent", "after accept"): (None, True),
    ("silent", "after a part fill"): (Fault.PARTIAL, True),
    RESTING: (None, True),
    RECOVERY: (Fault.RESTART, True),
}
#: The broker fills the buy and refuses the order that rests its stop (201): shares held bare.
REFUSED_STOP: Cell = ("201", "while resting the stop")
#: The desk dies with its buy left working; at its restart the cancel is answered late (202: the
#: broker cancelled, the answer came after the wait ended) or refused for an order the broker no
#: longer knows (10147). True: the broker no longer knows it.
LATE_CANCELS: dict[Cell, bool] = {("202", "after accept"): False, ("10147", "after accept"): True}
BUILT: frozenset[Cell] = (
    frozenset(PLAYS) | frozenset(SILENCES) | frozenset(LATE_CANCELS) | {REFUSED_STOP}
)


class _Unstopped(Pretend):
    """A broker that fills the buy and refuses its stop as it rests: the shares held, no stop."""

    def place(self, order: Order | Sale) -> Report:
        report = super().place(order)
        if isinstance(order, Order) and self._stops.pop(order.line.symbol, None) is not None:
            raise Unprotected(f"{order.order_id}: 201, the broker refused its stop")
        return report


class _Silent(Pretend):
    """A broker whose answer to a place never ends: the desk hears TimeoutError, not the report."""

    def __init__(self, *args: Any, heard: bool, resting: bool = False) -> None:
        super().__init__(*args)
        self._heard, self._resting = heard, resting
        self.silenced = False  #: the place met its silence

    def place(self, order: Order | Sale) -> Report:
        if self._resting and order.line.symbol not in self._stops:  #: silent once a stop rests
            return super().place(order)
        if self._heard:  #: it has the order (and fills what it fills) before it falls silent
            with suppress(Disconnected):
                super().place(order)
        self.silenced = True
        raise TimeoutError(f"{order.order_id}: the broker gave no end to its answer")

    def _link(self) -> None:
        """The first call after a RESTART's crash meets the silence, never a broken link."""
        if self._down:
            self._down, self.silenced = False, True
            raise TimeoutError("the broker gave no end to its answer at the desk's restart")


class _LateCancel(Pretend):
    """A broker whose first cancel of a working order is answered late, or refused as unknown."""

    def __init__(self, *args: Any, unknown: bool) -> None:
        super().__init__(*args)
        self._unknown = unknown
        self.played = False  #: the cancel met its late answer

    def cancel(self) -> tuple[str, ...]:
        self._link()
        if self.played or not self.working():
            return super().cancel()
        self.played, ids = True, super().cancel()  #: the broker ends the order either way
        if self._unknown:
            raise NotCancelled("10147: the broker knows no such order", (), ids)
        raise TimeoutError("202: the cancel's answer came after the wait ended")


def pretend(cell: Cell, archive: Mapping[Line, Sequence[Bar]]) -> Pretend:
    """The pretend broker set to play the cell on the archive's first line."""
    symbol = next(iter(archive)).symbol
    if cell == REFUSED_STOP:
        return _Unstopped(archive, {}, set())
    if cell in SILENCES:
        play, heard = SILENCES[cell]
        breaks = set() if cell in (RESTING, RECOVERY) else {symbol}
        faulted = {} if play is None else {symbol: play}
        return _Silent(archive, faulted, breaks, heard=heard, resting=cell == RESTING)
    if cell in LATE_CANCELS:
        return _LateCancel(archive, {symbol: Fault.STRAND}, set(), unknown=LATE_CANCELS[cell])
    play = PLAYS[cell]
    breaks = {symbol} if play in (None, Fault.PARTIAL) else set()
    return Pretend(archive, {} if play is None else {symbol: play}, breaks)


def summary() -> str:
    """The matrix counted: how many cells are built and how many are not yet."""
    unbuilt = len(CELLS) - len(BUILT)
    return f"fault matrix: {len(BUILT)} of {len(CELLS)} cells built, {unbuilt} not yet built"


def unreconciled(causes: Sequence[str]) -> str | None:
    """A world's lived days, each the cause its book ended unlike the broker's ("" when alike):
    None within the limit, else the RED line naming the days counted and each cause's share."""
    odd = Counter(c for c in causes if c)
    if not causes or Decimal(odd.total()) / len(causes) <= UNRECONCILED_LIMIT:
        return None
    by = ", ".join(f"{cause} {n}" for cause, n in sorted(odd.items()))
    head = f"RED unreconciled days: {odd.total()} of {len(causes)}"
    return f"{head} past {UNRECONCILED_LIMIT:.0%} ({by})"


def _steps(root: Path, broker: Pretend, order: Order, settings: Settings) -> tuple[bool, bool]:
    """The fault, then the steps after it; whether the fault played and trading resumed."""
    try:  #: the fault; the next step settles it
        played = book.send(root, broker, order, settings).blocker is Blocker.BROKER
    except Crash:  #: the desk hung up here: its note stays, the broker has the order
        played = True
    with suppress(TimeoutError, NotCancelled):  #: a step that met a silence or a late cancel ends
        book.send(root, broker, order, settings)
    book.send(root, broker, order, settings)  #: asked once more: answered, never resent
    try:
        blocker = book.send(
            root, broker, replace(order, order_id=f"{order.order_id}-next"), settings
        ).blocker
    except Stopped as refused:  #: the next order refused: trading did not resume
        blocker = refused.blocker
    return played, blocker is None


def run(cell: Cell, root: Path, broker: Pretend, order: Order, settings: Settings) -> list[str]:
    """Send the buy through the cell's fault (the broker, open, holds it for the order's line);
    the promises it broke, none when it kept them all."""
    if cell not in BUILT:
        raise NotImplementedError(f"fault matrix cell {cell} is not yet built")
    if cell == RESTING:  #: the buy answered, its stop resting; the next buy meets the silence
        book.send(root, broker, order, settings)
        broke = _silent(root, broker, replace(order, order_id=f"{order.order_id}-next"), settings)
        with suppress(book.Alarm, Stopped):  #: the first buy asked again: found, never resent
            book.send(root, broker, order, settings)
        return broke + [PROMISES[0]] * (broker.submitted().count(order.order_id) > 1)
    if cell in SILENCES.keys() - {RECOVERY}:
        return _silent(root, broker, order, settings)
    if cell == REFUSED_STOP:
        return _unstopped(root, broker, order, settings)
    try:
        played, resumed = _steps(root, broker, order, settings)
    except book.Alarm as alarm:
        twice = [PROMISES[0]] * (broker.submitted().count(order.order_id) > 1)
        return [f"{PROMISES[3]}: {alarm}", *twice]  #: an alarm never hides a buy sent twice
    return _kept(root, broker, order, played=played, resumed=resumed)


def _kept(root: Path, broker: Pretend, order: Order, *, played: bool, resumed: bool) -> list[str]:
    """The promises the steps after the cell's fault broke, none when they kept them all."""
    broke = [] if played else ["the cell's fault was not played"]
    if isinstance(broker, _LateCancel) and not broker.played:
        broke.append("the cell's cancel was not played")
    if broker.submitted().count(order.order_id) != 1:
        broke.append(PROMISES[0])
    if book.fills(root) != broker.fills() or book.reconcile(root, broker):
        broke.append(PROMISES[1])
    if not resumed or book.killed(root) is not None:
        broke.append(PROMISES[2])
    if dict(broker.holdings()) != dict(broker.stops()):
        broke.append(PROMISES[4])
    return broke


def _silent(root: Path, broker: Pretend, order: Order, settings: Settings) -> list[str]:
    """A broker silent around the buy: one that holds the order is found by its number and leaves
    the switch off; one that holds nothing is a true unknown, the switch goes on. Either way the
    order is not sent again, and every share the broker holds rests under its stop."""
    with suppress(book.Alarm):
        book.send(root, broker, order, settings)
    seen = broker.report(order.order_id)
    held = seen is not None and seen.reason is None  #: the broker filled the order whole
    with suppress(Stopped):  #: asked again: refused or answered, never sent twice
        book.send(root, broker, order, settings)
    broke = (
        []
        if isinstance(broker, _Silent) and broker.silenced
        else ["the cell's fault was not played"]
    )
    if (book.killed(root) is not None) is held:
        broke.append(f"{PROMISES[3]}: {'pulled' if held else 'left off'} by a silence")
    if broker.submitted().count(order.order_id) > 1:
        broke.append(PROMISES[0])
    if dict(broker.holdings()) != dict(broker.stops()):
        broke.append(PROMISES[4])
    return broke


def _unstopped(root: Path, broker: Pretend, order: Order, settings: Settings) -> list[str]:
    """The buy filled and its stop refused (201): the desk itself halts buying and tells him of
    the bare line, the switch left off, and the buy asked again is never sent twice."""
    told: list[str] = []
    for _ in range(2):  #: the refusal, then the buy asked again
        with suppress(book.Alarm, Stopped):
            book.send(root, broker, order, settings, tell=lambda key, _: told.append(key))
    broke = []
    if broker.submitted().count(order.order_id) != 1:
        broke.append(PROMISES[0])
    if book.killed(root) is not None:
        broke.append(f"{PROMISES[3]}: pulled by a refused stop")
    if not (told and halt.in_force(root)):
        broke.append(f"{PROMISES[4]}: the bare line left unsaid")
    return broke


A, MON = Line("A", "LSE", "GBP", 1), date(2025, 11, 10)
BAR = Bar(MON, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1)
ORDER = Order("o-1", A, 10, *map(Decimal, (50, 1, 45)))


def _run(cell: Cell, root: Path, plant: str = "") -> list[str]:
    broker = pretend(cell, {A: (BAR,)})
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
    return run(cell, root, broker, ORDER, Settings(Decimal(10_000)))


def _keeps_its_promises_and_a_plant_turns_it_red(cell: Cell, tmp_path: Path) -> None:
    assert _run(cell, tmp_path / "ok") == []
    assert PROMISES[0] in _run(cell, tmp_path / "resend", "resend")
    assert PROMISES[3] in _run(cell, tmp_path / "kill", "kill")[0]


def test_the_table_names_every_class_and_moment_and_counts_what_is_not_built() -> None:
    for name in ("1100", "1101", "1102", "2110", "2103", "2157", "2158", "201", "202", "10147"):
        assert name in CLASSES
    assert {"100", "162", "hang-up"} <= set(CLASSES) and len(MOMENTS) == 5
    assert len(CELLS) == len(CLASSES) * 5 and set(BUILT) <= set(CELLS)
    assert len(BUILT) == 31 and "31 of 330 cells built" in summary()
    assert f"{len(BUILT)} of {len(CELLS)} cells built" in summary()
    with pytest.raises(NotImplementedError):
        run(("201", "before transmit"), Path(), None, ORDER, None)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "cell",
    sorted(BUILT - SILENCES.keys() - LATE_CANCELS.keys() - {REFUSED_STOP}),
)
def test_a_built_cell_keeps_its_promises_and_a_planted_resend_or_kill_turns_it_red(
    tmp_path: Path, cell: Cell
) -> None:
    _keeps_its_promises_and_a_plant_turns_it_red(cell, tmp_path)


@pytest.mark.parametrize("link", ["1100", "1101", "1102", "2110", "2157"])
def test_link_news_before_the_send_is_built_for_every_link_class_and_keeps_its_promises(
    tmp_path: Path, link: str
) -> None:
    assert PLAYS[(link, "before transmit")] is Fault.DISCONNECT
    _keeps_its_promises_and_a_plant_turns_it_red((link, "before transmit"), tmp_path)


@pytest.mark.parametrize("link", ["1100", "1101", "1102", "2110", "2157"])
def test_link_news_after_a_part_fill_is_built_for_every_link_class_and_keeps_its_promises(
    tmp_path: Path, link: str
) -> None:
    assert PLAYS[(link, "after a part fill")] is Fault.PARTIAL
    broker = pretend((link, "after a part fill"), {A: (BAR,)})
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
    assert PLAYS[cell] is Fault.RESTART
    _keeps_its_promises_and_a_plant_turns_it_red(cell, tmp_path)


@pytest.mark.parametrize("cell", sorted(LATE_CANCELS))
def test_a_lost_link_and_a_late_cancel_never_buy_twice(tmp_path: Path, cell: Cell) -> None:
    """The desk dies with its buy working; the cancel at its restart is answered late (202) or
    refused for an order the broker no longer knows (10147): bought once, no share bare."""
    broker = pretend(cell, {A: (BAR,)})
    broker.open(MON)
    assert run(cell, tmp_path / "ok", broker, ORDER, Settings(Decimal(10_000))) == []
    assert broker.played and broker.submitted().count(ORDER.order_id) == 1  # type: ignore[attr-defined]
    assert PROMISES[0] in _run(cell, tmp_path / "resend", "resend")


def test_a_hang_up_before_the_send_is_built_and_keeps_its_promises(tmp_path: Path) -> None:
    assert PLAYS[("hang-up", "before transmit")] is Fault.DISCONNECT
    _keeps_its_promises_and_a_plant_turns_it_red(("hang-up", "before transmit"), tmp_path)


def test_an_order_the_broker_rejects_after_accepting_it_is_built_and_keeps_its_promises(
    tmp_path: Path,
) -> None:
    assert PLAYS[("201", "after accept")] is Fault.REJECT
    _keeps_its_promises_and_a_plant_turns_it_red(("201", "after accept"), tmp_path)


@pytest.mark.parametrize("moment", sorted(m for _, m in SILENCES if m != RESTING[1]))
def test_a_broker_silent_around_an_order_leaves_no_share_bare_and_no_buy_twice(
    tmp_path: Path, moment: str
) -> None:
    cell = ("silent", moment)
    assert cell in BUILT and _run(cell, tmp_path / "ok") == []
    broker = pretend(cell, {A: (BAR,)})
    broker.open(MON)
    broker.stops = lambda: ()  # type: ignore[method-assign]
    bare = run(cell, tmp_path / "bare", broker, ORDER, Settings(Decimal(10_000)))
    assert (PROMISES[4] in bare) == (moment != "before transmit")


def test_a_broker_silent_at_each_moment_leaves_no_share_bare_and_no_buy_twice(
    tmp_path: Path,
) -> None:
    assert {("silent", m) for m in MOMENTS} <= BUILT
    broker = pretend(RECOVERY, {A: (BAR,)})
    broker.open(MON)  #: the restart's silence is played, and the held buy never sent again
    assert run(RECOVERY, tmp_path, broker, ORDER, Settings(Decimal(10_000))) == []
    assert broker.silenced and broker.submitted().count(ORDER.order_id) == 1  # type: ignore[attr-defined]
    assert PROMISES[0] in _run(RECOVERY, tmp_path / "re", "resend")


def test_a_broker_silent_while_a_stop_rests_leaves_no_share_bare_and_no_buy_twice(
    tmp_path: Path,
) -> None:
    planted = {"": None, "bare": PROMISES[4], "resend": PROMISES[0]}
    for plant, promise in planted.items():
        broker = pretend(RESTING, {A: (BAR,)})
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
        broke = run(RESTING, tmp_path / plant, broker, ORDER, Settings(Decimal(10_000)))
        assert broker.silenced and dict(broker.holdings())  # type: ignore[attr-defined]
        assert broke == [] if promise is None else promise in broke


def test_a_refused_stop_is_never_left_unsaid(tmp_path: Path) -> None:
    """201 as the stop rests: the buy filled, its stop refused. The desk halts buying and tells him,
    the switch off; a refusal the desk never hears, or one that pulls the switch, is red."""
    planted = {"": None, "unsaid": PROMISES[4], "kill": PROMISES[3]}
    for plant, promise in planted.items():
        broker = pretend(REFUSED_STOP, {A: (BAR,)})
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
        broke = run(REFUSED_STOP, tmp_path / plant, broker, ORDER, settings)
        assert dict(broker.holdings()) and not dict(broker.stops())
        assert broke == [] if promise is None else any(b.startswith(promise) for b in broke), broke


def test_a_world_past_the_unreconciled_day_limit_is_red_by_name() -> None:
    clean = [""] * 95 + ["stop sold"] * 5
    assert unreconciled(clean) is None and unreconciled([]) is None
    tenth = [""] * 9 + ["share gap"]
    red = unreconciled(tenth * 10)
    assert red and red.startswith("RED unreconciled days: 10 of 100") and "share gap 10" in red


def _pretend_pair(cells: Sequence[Cell], archive: Mapping[Line, Sequence[Bar]]) -> Pretend:
    """One pretend broker playing each plain built cell on the archive's line of its place."""
    faulted: dict[str, Fault] = {}
    breaks: set[str] = set()
    for cell, line in zip(cells, archive, strict=True):
        if cell not in PLAYS:
            raise NotImplementedError(f"fault matrix cell {cell} cannot be paired")
        play = PLAYS[cell]
        if play is not None:
            faulted[line.symbol] = play
        if play in (None, Fault.PARTIAL):
            breaks.add(line.symbol)
    return Pretend(archive, faulted, breaks)


def _run_pair(
    cells: Sequence[Cell],
    root: Path,
    broker: Pretend,
    orders: Sequence[Order],
    settings: Settings,
) -> list[str]:
    """Each order sent through its cell's fault in one day; the promises broken, none when kept."""
    broke: list[str] = []
    try:
        for _, order in zip(cells, orders, strict=True):  #: one cell for each order
            played, resumed = _steps(root, broker, order, settings)
            broke += _kept(root, broker, order, played=played, resumed=resumed)
    except book.Alarm as alarm:
        broke.append(f"{PROMISES[3]}: {alarm}")
    twice = any(broker.submitted().count(o.order_id) > 1 for o in orders)
    return list(dict.fromkeys(broke + [PROMISES[0]] * twice))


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
    assert PROMISES[0] in resent


def test_the_fault_matrix_lives_beside_its_tests_and_takes_no_room_in_the_desk() -> None:
    """The broker fault matrix (R-RUNNER-392) is run by its own tests alone: no night, job or
    module of the desk runs it, so it sits beside those tests and its lines leave desk/ for code
    the desk runs."""
    root = Path(__file__).resolve().parents[2]
    assert importlib.util.find_spec("desk.simcity_faults") is None, "the matrix still sits in desk/"
    money = (root / "manifest" / "money.toml").read_text(encoding="utf-8")
    assert "desk/simcity_faults.py" not in money, "the lane still lists the matrix as a desk module"
    assert "def test_the_table_names_every_class_and_moment_and_counts_what_is_not_built" in (
        root / "tests" / "unit" / "test_simcity_faults.py"
    ).read_text(encoding="utf-8"), "the matrix's own count of built cells is still a test"
