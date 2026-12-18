"""simcity_faults: THE BROKER FAULT MATRIX (R-RUNNER-392). Every message class IBKR can send,
crossed with every moment of a send; each cell holds the promises the desk must keep there.
A cell is built (run drives it through the send path) or listed as not yet built, counted and
printed; an unbuilt cell raises NotImplementedError and never passes."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from contextlib import suppress
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from typing import Any

from desk import book, halt
from desk.broker import Crash, Disconnected, Fault, Pretend, Report
from desk.halt import Blocker, Stopped
from desk.lines import Line
from desk.orders import Order, Sale, Settings
from desk.paper import LINK
from desk.placing import Unprotected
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
#: stop rests it answers the buy and its stop, then falls silent at the next call; in recovery
#: the desk's first call after its crash (RESTART) is the one never answered.
SILENCES: dict[Cell, tuple[Fault | None, bool]] = {
    ("silent", "before transmit"): (None, False),
    ("silent", "after accept"): (None, True),
    ("silent", "after a part fill"): (Fault.PARTIAL, True),
    ("silent", "while resting the stop"): (None, True),
    ("silent", "during recovery"): (Fault.RESTART, True),
}
ANSWERED_FIRST = ("while resting the stop", "during recovery")  #: silences after a clean answer
#: The broker refuses the order that places the stop (201) after the buy has filled.
REFUSALS: frozenset[Cell] = frozenset({("201", "while resting the stop")})
BUILT: frozenset[Cell] = frozenset(PLAYS) | frozenset(SILENCES) | REFUSALS


class _Unstopped(Pretend):
    """A broker that fills the buy and refuses the stop as it is placed: shares held, no stop."""

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self.refused = False  #: a stop was refused

    def place(self, order: Order | Sale) -> Report:
        report = super().place(order)
        if isinstance(order, Order) and self._stops.pop(order.line.symbol, None) is not None:
            self.refused = True
            raise Unprotected(f"{order.order_id}: 201, the broker refused the stop")
        return report


class _Silent(Pretend):
    """A broker whose answer to a place never ends: the desk hears TimeoutError, not the report."""

    def __init__(self, *args: Any, heard: bool, moment: str) -> None:
        super().__init__(*args)
        self._heard = heard
        self._moment = moment
        self.silenced = False  #: the place met its silence

    def _link(self) -> None:
        """The first call after a crash, or after the stop was rested, meets the silence."""
        if self._down:
            self._down, self.silenced = False, True
            raise TimeoutError("the broker gave no end to its answer at the desk's restart")

    def place(self, order: Order | Sale) -> Report:
        if self._moment in ANSWERED_FIRST:  #: answered; silent after
            report = super().place(order)
            self._down = self._moment == "while resting the stop"  #: the next call is unanswered
            return report
        if self._heard:  #: it has the order (and fills what it fills) before it falls silent
            with suppress(Disconnected):
                super().place(order)
        self.silenced = True
        raise TimeoutError(f"{order.order_id}: the broker gave no end to its answer")


def pretend(cell: Cell, archive: Mapping[Line, Sequence[Bar]]) -> Pretend:
    """The pretend broker set to play the cell on the archive's first line."""
    symbol = next(iter(archive)).symbol
    if cell in REFUSALS:
        return _Unstopped(archive, {}, set())
    if cell in SILENCES:
        play, heard = SILENCES[cell]
        return _Silent(
            archive,
            {} if play is None else {symbol: play},
            {symbol} if cell[1] not in ANSWERED_FIRST else set(),
            heard=heard,
            moment=cell[1],
        )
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
    if cell in SILENCES:
        return _silent(root, broker, order, settings)
    if cell in REFUSALS:
        return _unstopped(root, broker, order, settings)
    try:
        played, resumed = _steps(root, broker, order, settings)
    except book.Alarm as alarm:
        return [f"{PROMISES[3]}: {alarm}"]
    broke = [] if played else ["the cell's fault was not played"]
    if broker.submitted().count(order.order_id) != 1:
        broke.append(PROMISES[0])
    if book.fills(root) != broker.fills() or book.reconcile(root, broker):
        broke.append(PROMISES[1])
    if not resumed or book.killed(root) is not None:
        broke.append(PROMISES[2])
    return broke


def _unstopped(root: Path, broker: Pretend, order: Order, settings: Settings) -> list[str]:
    """A stop refused as it is placed (the broker's 201 reaches the desk): the buy stands once,
    and the desk itself, not the harness, halts buying and tells him of the bare line."""
    told: list[str] = []
    with suppress(book.Alarm, Stopped):
        book.send(root, broker, order, settings, tell=lambda key, _: told.append(key))
    broke = [] if isinstance(broker, _Unstopped) and broker.refused else ["not played"]
    if broker.submitted().count(order.order_id) != 1:
        broke.append(PROMISES[0])
    if not (told and halt.in_force(root)):
        broke.append(PROMISES[4])
    return broke


def _silent(root: Path, broker: Pretend, order: Order, settings: Settings) -> list[str]:
    """A broker silent around the buy: one that holds the order is found by its number and leaves
    the switch off; one that holds nothing is a true unknown, the switch goes on. Either way the
    order is not sent again, and every share the broker holds rests under its stop."""
    with suppress(book.Alarm, Crash):
        book.send(root, broker, order, settings)
    with suppress(TimeoutError, book.Alarm, Stopped):  #: a call made while the stop rests
        book.send(root, broker, order, settings)
    seen, answered = None, False
    for _ in range(2):  #: the first look may meet the silence of a restart; the next is answered
        with suppress(TimeoutError):
            seen, answered = broker.report(order.order_id), True
            break
    held = seen is not None and seen.reason is None  #: the broker filled the order whole
    with suppress(Stopped):  #: asked again: refused or answered, never sent twice
        book.send(root, broker, order, settings)
    broke = (
        []
        if isinstance(broker, _Silent) and broker.silenced
        else ["the cell's fault was not played"]
    )
    if not answered:
        broke.append("the broker never answered the look for the order")
    if (book.killed(root) is not None) is held:
        broke.append(f"{PROMISES[3]}: {'pulled' if held else 'left off'} by a silence")
    if broker.submitted().count(order.order_id) > 1:
        broke.append(PROMISES[0])
    if dict(broker.holdings()) != dict(broker.stops()):
        broke.append(PROMISES[4])
    return broke
