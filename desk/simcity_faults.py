"""simcity_faults: THE BROKER FAULT MATRIX (R-RUNNER-392). Every message class IBKR can send,
crossed with every moment of a send; each cell holds the promises the desk must keep there.
A cell is built (run drives it through the send path) or listed as not yet built, counted and
printed; an unbuilt cell raises NotImplementedError and never passes."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

from desk import book
from desk.broker import Crash, Fault, Pretend
from desk.halt import Blocker, Stopped
from desk.lines import Line
from desk.orders import Order, Settings
from desk.paper import LINK
from desk.store import Bar

#: The link news, and the broker that falls silent (no end to an answer in its time) beside it.
LINKED = frozenset({*LINK, "silent"})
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
#: restart). Each link message (paper.LINK), and the broker's silence, plays at four moments,
#: the hang-up at two.
PLAYS: dict[Cell, Fault | None] = {
    **{(c, "before transmit"): Fault.DISCONNECT for c in sorted({*LINKED, "hang-up"})},
    **{(c, "after accept"): None for c in sorted(LINKED)},
    **{(c, "after a part fill"): Fault.PARTIAL for c in sorted(LINKED)},
    **{(c, "during recovery"): Fault.RESTART for c in sorted(LINKED)},
    ("hang-up", "after accept"): Fault.CRASH,
    ("201", "after accept"): Fault.REJECT,
}
BUILT: frozenset[Cell] = frozenset(PLAYS)


def pretend(cell: Cell, archive: Mapping[Line, Sequence[Bar]]) -> Pretend:
    """The pretend broker set to play the cell on the archive's first line."""
    symbol, play = next(iter(archive)).symbol, PLAYS[cell]
    breaks = {symbol} if play in (None, Fault.PARTIAL) else set()
    faults = {} if play is None else {symbol: play}
    return Pretend(archive, faults, breaks, silent=cell[0] == "silent")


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
