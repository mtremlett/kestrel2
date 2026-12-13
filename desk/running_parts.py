"""running_parts - what running is built of, apart from the step: the recovery of a desk that
died part-way through an order (`recover`) and the one stop a line is left under (`_due`)."""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book, kill, paper, placing, reports
from desk.clearance import Check
from desk.listing import Listing, Unlisted
from desk.orders import is_zoo
from desk.paper import Resting
from desk.reports import HELD
from desk.running_notes import RECOVERED, notes

PUT_RIGHT = "The desk put right what a desk that stopped part-way left at the paper broker: {}."
#: how a line recovery could not leave under its one stop is told (unrested)
UNRESTED = "NOT left under its one stop, tried again at the next step"


def recover(
    root: Path,
    broker: placing.Paper,
    listings: Mapping[str, Listing | Unlisted],
    today: date,
    door: paper.Door,
    collect: Callable[[], None],
) -> tuple[str, ...]:
    """AFTER A RESTART: what a desk that died part-way through an order left at the broker,
    put right by the order's own rules (desk/placing.py), each thing done named. Every order
    of the desk's own still working is cancelled: what `place` did not see filled is never
    left working. The ledger takes (`collect`) the fills the broker made meanwhile. Then each
    line with a stop of the desk's own open on it, now or before that cancel (the broker ends
    a buy's stop with the buy), if its shares at the broker are the book's, is left under the one
    stop due (_due, Paper.settle). A line whose shares are not the book's is left as it is,
    for the day's check to name; so is one held under no stop at all and no level
    kept in the book; one with a level kept is given its newest buy's stop back. The zoo's
    shares, under stops of its own (paper.ZOO_CLIENT), are no part of the desk's: never given a
    second stop, and the desk's is for the shares those stops do not cover. A line whose stop the
    broker would not rest or cancel is said so (UNRESTED) and every other line is put right; the
    broker silent on a second line, those after are said so unasked (the step's time is bounded).
    A line with an order of the desk's adrift under its name is left as it is: a second stop beside
    one not read could sell twice. Nothing is done while the kill switch is on, or undrilled."""
    if book.killed(root) or not kill.drilled(root, today):
        return ()
    before = paper.read(door)
    did = [f"cancelled {name}, left working" for name in book.cancel_all(root, broker, today)]
    collect()
    held, account = book.positions(root), paper.read(door)
    newest = {  #: the desk's own newest buys: the zoo's stops are its own side's, never re-made
        f.symbol: f.order_id for f in book.fills(root) if f.quantity > 0 and not is_zoo(f.order_id)
    }
    bought, kept = set(newest.values()), book.levels(root)
    adrift = {o.symbol for o in reports.adrift(account.orders, listings, door)}
    silent = list[str]()  #: the lines the broker fell silent on
    for listed in listings.values():
        if isinstance(listed, Listing) and listed.line.symbol not in adrift:
            shares, stops = placing.on(account, listed, door)
            was = placing.on(before, listed, door)[1]
            symbol = listed.line.symbol
            buy = newest.get(symbol)  #: none: no buy of the desk's, so no kept stop to give back
            lost = f"{buy}-stop"  #: the stop the book kept a level for (R-MONEY-30)
            book_own = shares == held.get(symbol, 0)  #: the broker's whole line is the book's
            shares = paper.uncovered(account, listed.contract, shares, paper.ZOO_CLIENT, HELD)
            try:
                level = listed.floor(kept[lost]) if buy and lost in kept else None
                back = placing.Stop(shares, level, lost) if level is not None else None
                mine = (stops or was or back) and book_own
                for due in _due(shares, stops, was, bought, back) if mine else ():
                    if len(silent) > 1:
                        raise TimeoutError(f"not asked, the broker fell silent on {silent}")
                    broker.settle(listed, shares, stops, due)
                    under = f"one stop for {shares} shares" if due else "no stop, none of it held"
                    did.append(f"{symbol} left under {under}")
            except placing.UNMOVED as why:
                did.append(f"{symbol} {UNRESTED}: {why!r}")
                silent += [symbol] * isinstance(why, TimeoutError)
    return tuple(did)


def unrested(root: Path, last: Check) -> bool:
    """Whether the day's newest recovery could NOT leave a line under its one stop and the newest
    check (anyone's) still names one: then the next step checks and recovers again, though no
    round is due."""
    told = [n.words for n in notes(root) if (n.what, n.at.date()) == (RECOVERED, last.at.date())]
    return bool(last.found) and any(UNRESTED in words for words in told[-1:])


def _due(
    shares: Decimal,
    stops: Sequence[Resting],
    was: Sequence[Resting],
    bought: Collection[str],
    back: placing.Stop | None,
) -> tuple[placing.Stop | None, ...]:
    """The one stop a line found after a restart is to be left under, or None for none; and
    nothing at all for a line to be left as it is. The stop is for the shares held, at the
    level and under the name of the newest of the line's stops, open now (stops) or before
    the dead desk's orders were cancelled (was), whose buy the ledger holds a fill of: a
    stop that came with a buy that bought nothing gives no level, as after any order
    (placing._due). No share held, and no stop is due: one left resting could sell short.
    A line held with no stop at all is given back (back) the stop of its newest buy at the
    level the book kept (R-MONEY-30). Left as it is: a line already under one stop the broker
    holds for exactly its shares, a line held with no level kept, and one with no share and no
    stop."""
    if [(o.left, o.state in HELD) for o in stops] == [(shares, True)]:
        return ()
    levels = [
        (int(o.number), placing.Stop(shares, o.level, o.ref))
        for o in (*stops, *was)
        if o.level is not None and o.ref.removesuffix("-stop") in bought
    ]
    if not shares:
        return (None,) if stops else ()
    return (max(levels)[1],) if levels else (back,) if back and shares else ()
