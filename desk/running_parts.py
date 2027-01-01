"""running_parts - what running is built of, apart from the step: the recovery of a desk that
died part-way through an order (`recover`) and the one stop a line is left under (`_due`)."""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path

from desk import (
    bar_rounds,
    book,
    clearance,
    day_send,
    intraday,
    kill,
    listing,
    paper,
    placing,
    reports,
    venues,
)
from desk import conformance_tape as tape
from desk.broker import Fill
from desk.clearance import Check
from desk.lines import TRADED
from desk.listing import Listing, Unlisted
from desk.orders import ZOO_DAY, Sale, is_zoo
from desk.paper import Resting
from desk.reports import HELD
from desk.running_notes import MACHINERY, RECOVERED, VENUES, ZOO_NOTE, Desk, _note, notes

PUT_RIGHT = "The desk put right what a desk that stopped part-way left at the paper broker: {}."
#: how a line recovery could not leave under its one stop is told (unrested)
UNRESTED = "NOT left under its one stop, tried again at the next step"

ANSWER = 10.0  #: the seconds of silence a round gives the broker on the order tests' fills


FLAT_BY = timedelta(minutes=10)  #: before the close, an intraday test's share is sold, bar or none


def soak_held(root: Path, now: datetime) -> list[Sale]:
    """The sale owed of each share an intraday machinery test still holds on an open market: one
    bought an earlier day at once, today's within FLAT_BY of the close. One id a day for each
    of the two, so neither is sent twice and the morning's never stands for the close's."""
    held = book.own(root, book.positions(root), book.Side.ZOO)
    names = day_send._holders(root, book.Side.ZOO)
    owed = list[Sale]()
    for line in TRADED:
        name, bought = names.get(line.symbol, ("", now.date()))
        hours = venues.open_at(line.venue, now)
        if name not in intraday.ZOO_RULES or held[line.symbol] <= 0 or hours is None:
            continue
        late = hours.close - FLAT_BY <= now
        if now < hours.close and (late or bought < now.date()):
            at = hours.close if late else hours.open
            oid = f"{now:%Y%m%d}-{name}-{line.symbol}-{at:%H%M}S"
            owed.append(Sale(oid, line, held[line.symbol], session=now.date()))
    return owed


def sell_soak(desk: Desk, broker: placing.Paper, now: datetime, placed: list[book.Sent]) -> None:
    """Each sale owed once the step's rounds are done (soak_held, read now) put to the broker by
    the one send path, its answer on the record; one refused or not answered holds back no other.
    A share its own rule has sent a sale for in this step is left to the next. One that went on a
    stale price is told as every round's is, once the last has gone (bar_rounds.stale_told)."""
    root, told = desk.root, partial(_note, desk.root, now)
    tried = {tuple(s.order_id.split("-")[1:3]) for s in placed if s.order_id.endswith("S")}
    with bar_rounds.stale_told(desk, now, placed):
        for sale in soak_held(root, now):
            venue = sale.line.venue
            if tuple(sale.order_id.split("-")[1:3]) in tried:
                continue
            if not bar_rounds._trading(desk, venue, now):
                said = f"{sale.order_id}: not sent, {VENUES[venue]} shut before the order"
            else:
                try:
                    new = broker.report(sale.order_id) is None
                    sent = day_send._send(root, broker, sale, ZOO_DAY, told, None, round_=placed)
                    placed += [sent] * (new or sent.sale is not None)  #: one sent again too
                    said = f"{sent.order_id}, {sent.filled} shares done ({sent.reason or 'sent'})"
                except (TimeoutError, book.Alarm) as silent:
                    said = f"{sale.order_id}, 0 shares done (the broker did not answer: {silent})"
            what = f"{ZOO_NOTE} {venue} {now:%H%M} flat {sale.line.symbol}"
            told(what, f"{VENUES[venue]}, sold before the close: {said} ({MACHINERY}).")


class NotAsked(TimeoutError):
    """A line the step ran out of time before asking the broker for: never to be called silent."""


def _silent_kinds(kind: type[TimeoutError] = TimeoutError) -> Iterator[type[TimeoutError]]:
    """Every way the broker's silence ends a line, the one list `_each` and `_pending` share."""
    yield kind
    for sub in kind.__subclasses__():
        if sub is not NotAsked:
            yield from _silent_kinds(sub)


def order_test_leftovers(root: Path, now: datetime) -> list[str]:
    """Shares a died order test (conformance) left held, or its stop has since sold, are booked to
    its own book from the broker's fills (`_test_fills`) or its kept trail
    (`conformance_parts.booked`), never the desk's; then what it left resting on a line its
    own book does not hold is cancelled through the client that placed it. Each said; nothing is
    sent to buy or sell, nor asked where no test ran or one may be going."""
    from desk import conformance_parts  # imports the command, which imports the desk's step

    beside = root.parent / clearance.BESIDE
    if _going(beside, now) or not beside.exists():
        return []
    try:
        account = paper.whole()
    except OSError as down:  # the broker's link or silence
        return [f"the order tests' orders were not read: {down}"]
    said, account, held = _booked_first(root, now, account)
    for client in clearance.CONFORMANCE:
        try:
            said += conformance_parts.cancel_leftovers(paper.Door(int(client)), account, held)
        except conformance_parts.Unsettled as stuck:  # told; the day's check names it too
            said.append(str(stuck))
        except OSError as down:  # its client id taken, or the link lost
            said.append(f"client {client}'s orders were not cancelled: {down}")
    return said


def _going(beside: Path, now: datetime) -> bool:
    """Whether an order test may be running: a tape begun lately, with no end mark."""
    return any(
        now - datetime.strptime("".join(t.stem.split("-")[2:]), "%Y%m%d%H%M").replace(tzinfo=UTC)
        <= tape.RUN_LONGEST
        and not tape.tape_end(t).exists()
        for t in tape.tapes(beside)
    )


def _booked_first(
    root: Path, now: datetime, account: paper.Account
) -> tuple[list[str], paper.Account, set[str]]:
    """The order tests' shares booked to their own book before any cancel, each said; the account
    as last read; and the lines whose stops stay: those their book holds, and, while the fills are
    unread, each line in no book, where nothing is guessed (the desk's check names its shares)."""
    from desk import conformance_parts  # as order_test_leftovers

    beside, said = root.parent / clearance.BESIDE, list[str]()
    gaps = conformance_parts.unbooked(beside, account)
    try:
        told, account = _test_fills(root, now, account, gaps)
    except (OSError, ValueError) as unread:
        said.append(f"the order tests' fills were not read: {unread}")
        return said, account, {*gaps, *book.positions(beside)}
    for door in (paper.Door(int(client)) for client in clearance.CONFORMANCE):
        booked = conformance_parts.booked(beside, account, door, now.date(), told)
        said += [f"order test's own book: {s}" for s in booked]
    return said, account, set(book.positions(beside))


def _test_fills(
    root: Path, now: datetime, account: paper.Account, gaps: Collection[str]
) -> tuple[tuple[Fill, ...], paper.Account]:
    """The order tests' own fills the broker tells today on the lines in no book (gaps), by the
    client that placed each, through the desk's one door, and the account as it is once they are
    read; nothing is asked when every line is booked."""
    if not gaps:
        return (), account
    door, lines = paper.Door(paper.DESK), [x for x in TRADED if x.symbol in gaps]
    listings = listing.kept(root, now, lines, door, ANSWER)
    made = reports.read(door, ANSWER)
    each = (reports.fills(made, listings, paper.Door(int(c))) for c in clearance.CONFORMANCE)
    return tuple(f for fills in each for f in fills.ours), paper.whole(seconds=ANSWER)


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
    of the desk's own still working is cancelled; one the broker refuses is its own line's
    fault (_refused), the rest put right. Each line whose shares at the broker are the book's
    is left under the one stop due (_due), any other as it is; the zoo's shares keep their own
    stops (_zoo). A line whose stop the broker would not rest is said so (_each). Nothing is
    done while the kill switch is on, or undrilled."""
    if book.killed(root) or not kill.drilled(root, today):
        return ()
    before = paper.read(door)
    try:
        ended, refused = book.cancel_all(root, broker, today), tuple[str, ...]()
    except placing.NotCancelled as err:  #: its own line's fault, kept apart (_refused)
        ended, refused = err.cancelled, err.refused
    did = [f"cancelled {name}, left working" for name in ended]
    held_up = [o for o in before.orders if o.ref in refused]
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
            if stuck := [o.ref for o in held_up if o.contract == listed.contract]:
                owing[symbol] = partial(_refused, stuck)
                continue
            shares, stops = placing.on(account, listed, door)
            was = placing.on(before, listed, door)[1]
            if shares != held.get(symbol, 0):  #: the broker's whole line is not the book's
                continue
            zoo, bare = _zoo(root, broker, account, listed, door, kept)
            shares = paper.uncovered(account, listed.contract, shares, paper.ZOO_CLIENT, HELD)
            shares = max(shares - bare, Decimal(0))
            lost = f"{newest[symbol]}-stop" if symbol in newest else ""
            back = (lost, kept[lost]) if lost in kept else None
            desk = partial(_one, broker, listed, shares, stops, was, bought, back)
            owing[symbol] = partial(_both, desk, zoo, sum(o.left for o in stops) <= shares)
    return (*did, *_told_once(root, today, owing))


def _refused(stuck: list[str], _silent: Sequence[str]) -> str:
    """A line whose order the broker would not cancel: no stop beside it, said by _each."""
    raise placing.NotCancelled(f"its cancel refused: {stuck}", refused=stuck)


def _zoo(
    root: Path,
    broker: placing.Paper,
    account: paper.Account,
    listed: Listing,
    door: paper.Door,
    kept: Mapping[str, Decimal],
) -> tuple[Callable[[], str] | None, Decimal]:
    """The zoo's lost stop on a line, ready to be put back, and the shares it is for: the zoo's
    own held (book.own), where no zoo stop is held and a level was kept for its newest buy."""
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
    stop for more than the desk's shares (not fits), which could sell the zoo's twice."""
    done = desk(silent)
    if zoo is None or not (done or fits):
        return done
    if len(silent) > 1:
        raise NotAsked(f"not asked, the broker fell silent on {silent}")
    return " and ".join(filter(None, (done, zoo())))


def _told_once(
    root: Path, today: date, owing: Mapping[str, Callable[[Sequence[str]], str]]
) -> Iterator[str]:
    """Each line's recovery, lines the broker never answered for at the last step asked last, and
    a refusal told then not told again."""
    owed = _pending(root, today)
    asked = dict(sorted(owing.items(), key=lambda item: owed.get(item[0], (False, ""))[0]))
    said = list(_each(asked))
    named = {w.split()[0] for w in said}
    said += [f"{symbol} left as it is" for symbol in owed if symbol not in named]
    told = {piece for _, piece in owed.values()}
    return iter([w for w in said if UNRESTED not in w or w not in told])


def _pending(root: Path, day: date) -> dict[str, tuple[bool, str]]:
    """The lines the day's recoveries said NOT left under their stop and never since said left,
    each with whether the broker never answered for it and the words said of it since its last
    'left' note (a refusal told once is still owed; one after a recovery is told anew)."""
    pending = dict[str, tuple[bool, str]]()
    for note in notes(root):
        if (note.what, note.at.date()) == (RECOVERED, day):
            pre, post = PUT_RIGHT.split("{}")
            for piece in note.words.removeprefix(pre).removesuffix(post).split("; "):
                symbol, _, said = piece.partition(" ")
                if said.startswith(UNRESTED):
                    silent = tuple(f"{UNRESTED}: {k.__name__}(" for k in _silent_kinds())
                    pending[symbol] = (said.startswith(silent), piece)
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
    the stop the book kept for its newest buy. Silent on two lines (silent): not asked."""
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
    check still names one: then the next step recovers again, though no round is due."""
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
    holds for exactly its shares at the level kept (at another level it is put back at it), a line
    held with no level kept, and one with no share and no stop."""
    if [(o.left, o.state in HELD) for o in stops] == [(shares, True)] and (
        back is None or stops[0].level in (None, back.level)
    ):
        return ()
    levels = [
        (int(o.number), placing.Stop(shares, o.level, o.ref))
        for o in (*stops, *was)
        if o.level is not None and o.ref.removesuffix("-stop") in bought
    ]
    if not shares:
        return (None,) if stops else ()
    if back and [(o.left, o.state in HELD) for o in stops] == [(shares, True)]:
        return (back,)
    return (max(levels)[1],) if levels else (back,) if back and shares else ()
