"""running_parts - what running is built of, apart from the step: the recovery of a desk that
died part-way through an order (`recover`) and the one stop a line is left under (`_due`)."""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from functools import partial
from pathlib import Path

from desk import book, clearance, kill, paper, placing, reports
from desk import conformance_tape as tape
from desk.clearance import Check
from desk.listing import Listing, Unlisted
from desk.orders import is_zoo
from desk.paper import Resting
from desk.reports import HELD
from desk.running_notes import RECOVERED, notes

PUT_RIGHT = "The desk put right what a desk that stopped part-way left at the paper broker: {}."
#: how a line recovery could not leave under its one stop is told (unrested)
UNRESTED = "NOT left under its one stop, tried again at the next step"


class NotAsked(TimeoutError):
    """A line the step ran out of time before asking the broker for: never to be called silent."""


def _silent_kinds(kind: type[TimeoutError] = TimeoutError) -> Iterator[type[TimeoutError]]:
    """Every way the broker's silence ends a line, the one list `_each` and `_pending` share."""
    yield kind
    for sub in kind.__subclasses__():
        if sub is not NotAsked:
            yield from _silent_kinds(sub)


def order_test_leftovers(root: Path, now: datetime) -> list[str]:
    """Shares a died order test (conformance) left held are booked to its own book from its kept
    trail (`conformance_parts.booked`), never the desk's, and said; then what it left resting at
    the broker on a line its own book does not hold is cancelled, each market's through the
    client that placed it, and said; nothing is sent to buy or sell, and no other client's order
    is touched. Nothing is asked where no order test has run, or while one may still be going.
    A connection that fails is said, never raised: it stops no round, and the day's check names
    what is left."""
    from desk import conformance_parts  # imports the command, which imports the desk's step

    beside = root.parent / clearance.BESIDE
    going = any(
        now - datetime.strptime("".join(t.stem.split("-")[2:]), "%Y%m%d%H%M").replace(tzinfo=UTC)
        <= tape.RUN_LONGEST
        and not tape.tape_end(t).exists()
        for t in beside.glob("trades-*-*-*.csv")
    )
    if going or not beside.exists():
        return []
    try:
        account = paper.whole()
    except OSError as down:  # the broker's link or silence
        return [f"the order tests' orders were not read: {down}"]
    said = [  # shares a died run left held, booked to its own book first: never its stop cancelled
        f"order test's own book: {s}"
        for client in clearance.CONFORMANCE
        for s in conformance_parts.booked(beside, account, paper.Door(int(client)), now.date())
    ]
    held = set(book.positions(beside))
    for client in clearance.CONFORMANCE:
        try:
            said += conformance_parts.cancel_leftovers(paper.Door(int(client)), account, held)
        except conformance_parts.Unsettled as stuck:  # told; the day's check names it too
            said.append(str(stuck))
        except OSError as down:  # its client id taken, or the link lost
            said.append(f"client {client}'s orders were not cancelled: {down}")
    return said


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
    second stop, and the desk's is for the shares those stops do not cover. Zoo shares held
    with no stop are given the zoo's newest buy's stop back, for those shares only (_zoo). A line
    whose stop the broker would not rest or cancel is said so (_each) and every other line is put
    right; one with an order adrift is left, lest two stops sell twice. Nothing is done while the
    kill switch is on, or undrilled."""
    if book.killed(root) or not kill.drilled(root, today):
        return ()
    before = paper.read(door)
    did = [f"cancelled {name}, left working" for name in book.cancel_all(root, broker, today)]
    collect()
    held, account = book.positions(root), paper.read(door)
    #: the desk's own buys, newest last: the zoo's stops are its own side's, never re-made here
    buys = [f for f in book.fills(root) if f.quantity > 0 and not is_zoo(f.order_id)]
    newest, bought = {f.symbol: f.order_id for f in buys}, {f.order_id for f in buys}
    kept = book.levels(root)
    adrift = {o.symbol for o in reports.adrift(account.orders, listings, door)}
    owing = dict[str, Callable[[Sequence[str]], str]]()  #: by line, its one stop to be
    for listed in listings.values():
        if isinstance(listed, Listing) and (symbol := listed.line.symbol) not in adrift:
            shares, stops = placing.on(account, listed, door)
            was = placing.on(before, listed, door)[1]
            if shares != held.get(symbol, 0):  #: the broker's whole line is not the book's
                continue
            zoo, bare = _zoo(root, broker, account, listed, door, kept)
            shares = paper.uncovered(account, listed.contract, shares, paper.ZOO_CLIENT, HELD)
            shares = max(shares - bare, Decimal(0))
            #: the stop the book kept a level for (R-MONEY-30); none: no buy of the desk's
            lost = f"{newest[symbol]}-stop" if symbol in newest else ""
            back = (lost, kept[lost]) if lost in kept else None
            desk = partial(_one, broker, listed, shares, stops, was, bought, back)
            owing[symbol] = partial(_both, desk, zoo, sum(o.left for o in stops) <= shares)
    return (*did, *_told_once(root, today, owing))


def _zoo(
    root: Path,
    broker: placing.Paper,
    account: paper.Account,
    listed: Listing,
    door: paper.Door,
    kept: Mapping[str, Decimal],
) -> tuple[Callable[[], str] | None, Decimal]:
    """The zoo's lost stop on a line, ready to be put back, and the shares it is for: the zoo's
    own of those held (book.own, so a sale under any id is counted), where no zoo stop is held and
    a level was kept for the newest zoo buy."""
    symbol = listed.line.symbol
    shares = Decimal(book.own(root, book.positions(root), book.Side.ZOO).get(symbol, 0))
    bought = [f for f in book.fills(root) if f.symbol == symbol and f.quantity > 0]
    lost = next((f"{f.order_id}-stop" for f in reversed(bought) if is_zoo(f.order_id)), "")
    level = kept.get(lost)
    line, stops = placing.on(account, listed, replace(door, client=paper.ZOO_CLIENT))
    under = any(o.state in HELD for o in stops) or any(
        is_zoo(o.ref) for o in placing.on(account, listed, door)[1]
    )  #: a zoo stop resting under either client: a second one could sell twice
    if level is None or shares <= 0 or under:
        return None, Decimal(0)
    due = placing.Stop(shares, listed.floor(level), lost)

    def put_back() -> str:
        broker._side(True)[0].settle(listed, line, stops, due)
        return f"left with the zoo's stop for {shares} shares put back"

    return put_back, shares


def _both(
    desk: Callable[[Sequence[str]], str],
    zoo: Callable[[], str] | None,
    fits: bool,
    silent: Sequence[str],
) -> str:
    """The desk's side of a line settled, then the zoo's lost stop put back: never beside a desk
    stop left for more than the desk's shares (not fits), which could sell the zoo's twice."""
    done = desk(silent)
    if zoo is None or not (done or fits):
        return done
    if len(silent) > 1:
        raise NotAsked(f"not asked, the broker fell silent on {silent}")
    return " and ".join(filter(None, (done, zoo())))


def _told_once(
    root: Path, today: date, owing: Mapping[str, Callable[[Sequence[str]], str]]
) -> Iterator[str]:
    """Each line's recovery, the lines the broker never answered for at the last step asked
    last (so the lines behind them are reached), and a refusal told then not told again."""
    owed = _pending(root, today)
    asked = dict(sorted(owing.items(), key=lambda item: owed.get(item[0], (False, ""))[0]))
    said = list(_each(asked))
    named = {w.split()[0] for w in said}
    said += [f"{symbol} left as it is" for symbol in owed if symbol not in named]
    told = {piece for _, piece in owed.values()}
    return iter([w for w in said if UNRESTED not in w or w not in told])


def _pieces(words: str) -> list[str]:
    """What one recovery note said, line by line."""
    before, after = PUT_RIGHT.split("{}")
    return words.removeprefix(before).removesuffix(after).split("; ")


def _pending(root: Path, day: date) -> dict[str, tuple[bool, str]]:
    """The lines the day's recoveries said NOT left under their stop and never since said left,
    each with whether the broker never answered for it and the words said of it since its last
    'left' note (so a refusal told once is still owed, and one after a recovery is told anew)."""
    pending = dict[str, tuple[bool, str]]()
    for note in notes(root):
        if (note.what, note.at.date()) == (RECOVERED, day):
            for piece in _pieces(note.words):
                symbol, _, said = piece.partition(" ")
                if said.startswith(UNRESTED):
                    pending[symbol] = (
                        said.startswith(
                            tuple(f"{UNRESTED}: {k.__name__}(" for k in _silent_kinds())
                        ),
                        piece,
                    )
                else:
                    pending.pop(symbol, None)
    return pending


def _one(
    broker: placing.Paper,
    listed: Listing,
    shares: Decimal,
    stops: Sequence[Resting],
    was: Sequence[Resting],
    bought: Collection[str],
    kept: tuple[str, Decimal] | None,
    silent: Sequence[str],
) -> str:
    """One line left under the one stop due (_due), in words; none: it is left as it is. kept is
    the stop the book kept for its newest buy: its name and its level. The broker silent on
    two lines already (silent) is not asked: each silence is the step's time."""
    back = placing.Stop(shares, listed.floor(kept[1]), kept[0]) if kept else None
    for due in _due(shares, stops, was, bought, back):
        if len(silent) > 1:
            raise NotAsked(f"not asked, the broker fell silent on {silent}")
        broker.settle(listed, shares, stops, due)
        under = f"one stop for {shares} shares" if due else "no stop, none of it held"
        return f"left under {under}"
    return ""


def _each(owing: Mapping[str, Callable[[Sequence[str]], str]]) -> Iterator[str]:
    """Each line's own recovery made, said by its name. One the broker would not do, or never
    answered for (silent), is said (UNRESTED) and the next goes on."""
    silent = list[str]()
    for symbol, settle in owing.items():
        try:
            if done := settle(silent):
                yield f"{symbol} {done}"
        except placing.UNMOVED as why:
            yield f"{symbol} {UNRESTED}: {why!r}"
            silent += [symbol] * (not isinstance(why, NotAsked) and isinstance(why, TimeoutError))


def unrested(root: Path, last: Check) -> bool:
    """Whether the day's newest recovery could NOT leave a line under its one stop and the newest
    check (anyone's) still names one: then the next step checks and recovers again, though no
    round is due."""
    return bool(last.found) and bool(_pending(root, last.at.date()))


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
