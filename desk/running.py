"""running - THE DESK UNATTENDED, AND RECOVERED AFTER A RESTART. One step (`step`) does
whatever the desk owes at the moment it is given, each thing once; whoever keeps the desk
alive asks for a step every few minutes. A step remembers nothing: what is done is on the
records, what is not is done by the next, so a desk that died restarts by a step.

What a step owes, in this order, and only of a gateway that says it is ready:
- THE LEDGER takes the broker's fills; THE KILL SWITCH'S DRILL (`_drill`) runs once a day.
  A new fill it takes has the account checked in that step, or at the next until one is made.
- THE DAY'S CHECK (clearance.check) before each round, put right by `recover`: unclean, no order.
- THE DAY'S ORDERS (desk/rounds.py), a round for each venue while it trades; the send path asks
  the broker of every order first, so a round begun twice sends nothing twice. THE INTRADAY
  ROUNDS (desk/bar_rounds.py) follow; ZOO_ON adds the zoo's: a MACHINERY TEST, NOT EVIDENCE.
  Near a close, a share an intraday test still holds is then sold, bar or none (sell_soak).
- THE DAY'S RECORD (day.publish), once each market that traded has its closes kept.
- HIS MESSAGES (desk/running_say.py), last: no trading waits on one, none untaken fails a step.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from functools import partial
from pathlib import Path

from desk import (
    bar_rounds,
    book,
    clearance,
    day,
    gateway,
    goflat,
    halt,
    keeper,
    kill,
    listing,
    messenger,
    placing,
    rounds,
    soak_record,
    venues,
    watch,
)
from desk.book import Switch
from desk.gateway import Known, State
from desk.lines import TRADED
from desk.listing import Listing, Unlisted
from desk.running_notes import (
    DAY,
    RECOVERED,
    TROUBLE,
    UNCLEAN,
    VENUES,
    Desk,
    _note,
)
from desk.running_parts import (
    PUT_RIGHT,
    order_test_leftovers,
    sell_soak,
    soak_held,
    unrested,
)
from desk.running_parts import recover as recover
from desk.running_say import _say as _say

LEFTOVERS = "An order test left orders resting at the paper broker, now seen to: {}."
NOT_THE_BOOK = "The paper account is not the desk's book, so no order goes. Its check named: {}."
LINES_PARKED = (
    "The paper account differs from the desk's book on {}: those lines are parked and no order "
    "goes for them; every other line trades. Its check named: {}."
)
FAILED = (
    "A step of the desk failed; the next tries again: {}: {} (in {}). Its like today is not told."
)
UNDRILLED = (
    "today's rehearsal of the kill switch did not pass, so the desk sends no order, checks no "
    "account and makes no record until one does. It was a rehearsal on a pretend desk: no real "
    "order was involved. Each promise named next was NOT kept: {}"
)
ZOO_ON = "zoo-on-paper"  #: the one paper switch: this file in the desk's root turns the zoo on
DOWN_MARK = "gateway_down"  #: the file at root holding when the Gateway was first found down
FRESH_FILL = "unchecked_fill"  #: the file at root while a new fill awaits its check
NOT_READIED = (
    "today's record waits: the price store has not readied the day yet, so the rounds run and "
    "the record is made at the first step after it does: {}"
)
UNASKED = Known(State.UNWELL, gateway.UNWELL.format("the desk's knock on it failed"))


def _collect(desk: Desk, broker: placing.Paper, now: datetime) -> None:
    """The ledger takes the broker's fills, the day's rates first; may halt buying (collect)."""
    book.record_rates(desk.root, now.date(), desk.rates(now.date()))
    book.collect(desk.root, broker, TRADED, desk.room, lambda n, w: _note(desk.root, now, n, w))


def _clean(
    desk: Desk, broker: placing.Paper, listings: Mapping[str, Listing | Unlisted], now: datetime
) -> bool:
    """The day's check: is the paper account the desk's book? What it names is put right
    (recover) and checked again; what it still names he is told, and no order goes."""
    if left := order_test_leftovers(desk.root, now):
        _note(desk.root, now, "order test leftovers", LEFTOVERS.format("; ".join(left)))
    found = clearance.check(desk.root, now, desk.door).found or ()
    again = partial(_collect, desk, broker, now)  #: the ledger takes the recovery's fills
    if found and (did := recover(desk.root, broker, listings, now.date(), desk.door, again)):
        _note(desk.root, now, RECOVERED, PUT_RIGHT.format("; ".join(did)))
        found = clearance.check(desk.root, now, desk.door).found or ()
    if wide := clearance.account_wide(found):
        _note(desk.root, now, UNCLEAN, NOT_THE_BOOK.format("; ".join(found)))
    elif found:
        parked = ", ".join(sorted({line for f in found if (line := clearance.line_of(f))}))
        _note(desk.root, now, UNCLEAN, LINES_PARKED.format(parked, "; ".join(found)))
    return not wide


def down_since(root: Path, known: Known, now: datetime) -> datetime | None:
    """When the paper Gateway went down, if it is: the first moment found so, kept at root."""
    mark = root / DOWN_MARK
    if known.state not in (State.HIS, State.UNWELL):
        mark.unlink(missing_ok=True)
        return None
    if not mark.exists():
        mark.write_text(now.isoformat())
    return datetime.fromisoformat(mark.read_text())  # bounded: one timestamp, never grows


def _owed(desk: Desk, now: datetime) -> list[date]:
    """Sessions whose record is owed, oldest first; today's once each venue is past its auction."""
    root, today = desk.root, now.date()
    kept = day.records(root)
    first = min((fill.day for fill in book.fills(root)), default=today)
    since = kept[-1].day if kept else min(first, today) - DAY
    traded = {on for venue in VENUES for on in venues.sessions(venue, since + DAY, today)}
    shut = all(
        now >= venues.hours(venue, today).auction + keeper.HELD
        for venue in VENUES
        if venues.sessions(venue, today, today)
    )
    if shut and today in traded:
        try:
            tomorrow = {line.venue for line in desk.held(today + DAY)[0]}
        except keeper.Stale as unready:
            _note(root, now, f"{TROUBLE} not readied", NOT_READIED.format(unready))
            shut = False
        else:
            late = {v for v in VENUES if venues.sessions(v, today, today)} - tomorrow
            if late:
                _note(root, now, f"{TROUBLE} not readied", NOT_READIED.format(sorted(late)))
                shut = False
    return [on for on in sorted(traded) if on < today or shut]


def _drill(root: Path, now: datetime) -> None:
    """THE DAY'S DRILL of the kill switch (kill.drill), unless on record; a broken one is raised."""
    if (Switch.DRILLED, now.date()) not in {(to, at.date()) for at, to, _ in book.switch(root)}:
        try:
            kill.drill(root, now)
        except kill.Failed as broke:
            raise kill.Failed(UNDRILLED.format(broke)) from broke


def _stand(root: Path, broker: placing.Paper, now: datetime) -> None:
    """A halt in force takes the working buys down (a refused cancel is told), then the drill."""
    if halt.in_force(root) and (answer := broker.cancel_answer()).why:
        why = f"{answer.why}; refused {list(answer.refused)}, ended {list(answer.ended)}"
        _note(root, now, "halt cancel refused", why)
    _drill(root, now)


def _paper(desk: Desk, listings: Mapping[str, Listing | Unlisted], now: datetime) -> placing.Paper:
    """The desk's one broker at the paper Gateway, for a moment."""
    return placing.Paper(listings, desk.root, lambda: now, desk.door)


def _listed(desk: Desk, now: datetime) -> dict[str, Listing | Unlisted]:
    """Each line the master trades (lines.TRADED) as the paper broker lists it today."""
    return listing.kept(desk.root, now, TRADED, desk.door)


@contextmanager
def _or_flat(desk: Desk, now: datetime) -> Iterator[None]:
    """A read the step needs before go flat; if it fails, the halt is still called, nothing sold."""
    try:
        yield
    except Exception:  #: the fault is the step's own, raised once the halt stands
        goflat.step(desk.root, _paper(desk, {}, now), desk.room, now, sell=False)
        raise


def _made(rounds_: Sequence[Callable[[], object]]) -> Exception | None:
    """Each round in turn; a fault of its own is returned to be told, a lost broker raises."""
    stuck = None
    for made in rounds_:
        try:
            made()
        except Exception as failed:  #: one round's fault holds back no other
            if isinstance(failed, TimeoutError | ConnectionError):  #: the broker is gone
                raise
            stuck = stuck or failed
    return stuck


def _work(desk: Desk, now: datetime, seen: watch.Look | None) -> None:
    """What a step owes of a ready gateway: the drill and check first, then each round."""
    root = desk.root
    with _or_flat(desk, now):  #: every read before go flat: its failure still calls the halt
        due, owed = rounds._pending(root, now, seen), _owed(desk, now)
        last = clearance.checks(root)[-1:]
        checked = bool(last) and last[0].at.date() == now.date() and last[0].found is not None
        checked = checked and not unrested(root, last[0])  #: a line under no stop: tried again
        live = rounds._pending(root, now, seen, False) if bar_rounds._rules(desk) else []
        again = rounds._again(root, now, seen)
        awake = venues.uk_time(now).time() >= gateway.WAKES
        flat = bool(soak_held(root, now))
        fresh = root / FRESH_FILL
        check = bool(due or owed or live or again or flat) or (awake and not checked)
        if not (check or fresh.exists() or any(venues.open_at(venue, now) for venue in VENUES)):
            return
        listings = _listed(desk, now)
    broker = _paper(desk, listings, now)
    bar = placing.Paper(listings, root, lambda: now, desk.door, within=True)  #: R-RUNNER-468
    sound = False  #: a step whose record or drill failed halts buying but sells nothing
    try:
        had = len(book.fills(root))
        try:
            _collect(desk, broker, now)
        finally:  #: a fill kept by a collect that then failed is still to be checked
            if len(book.fills(root)) > had:
                fresh.touch()
        _stand(root, broker, now)
        sound = True
        if check or fresh.exists():
            if not _clean(desk, broker, listings, now):
                due, live, again, flat = [], [], {}, False
            fresh.unlink(missing_ok=True)
    finally:  #: a check that raises never holds back go flat's halt; its sales are refused
        if sold := goflat.step(root, broker, desk.room, now, sell=sound):
            _note(root, now, "go flat", f"{goflat.state(root)}: {'; '.join(sold)}")
    placed: list[book.Sent] = []  #: the step's one round list: at most paper.MAX_ORDERS sends
    stuck = _made(
        [partial(rounds._round, desk, broker, v, now, step=placed) for v in due]
        + [partial(rounds._round, desk, broker, v, now, s, placed) for v, s in again.items()]
        + [partial(bar_rounds.stops_first, desk, bar, live, now, placed)] * bool(live)
        + [partial(bar_rounds._intraday, desk, bar, v, now, placed) for v in live]
        + [partial(soak_record.record, desk, v, now) for v in live]
        + [partial(sell_soak, desk, bar, now, placed)] * flat
    )
    for on in owed:  #: a missed session's rates are kept first, as its own day would have
        book.record_rates(root, on, desk.rates(on))
        day.publish(root, desk.held(on + DAY)[0], broker, desk.room, on)
    if stuck:
        raise stuck


def _where(fault: BaseException) -> str:
    """The innermost desk function on a failure's traceback, as module.function."""
    where, trace = "outside the desk", fault.__traceback__
    while trace is not None:
        module = trace.tb_frame.f_globals.get("__name__", "")
        if module.startswith("desk."):
            where = f"{module}.{trace.tb_frame.f_code.co_name}"
        trace = trace.tb_next
    return where


def step(desk: Desk, now: datetime) -> None:
    """ONE STEP OF THE DESK UNATTENDED, at a moment in UTC: of a gateway that says it is ready,
    whatever is owed is done (_work) and kept as a round made. A step that fails
    goes on the record, the day's first, and the error is raised all the same. Done or failed, he
    is then told all he is owed (_say), the look's own among them."""
    if now.utcoffset() != timedelta(0):
        raise ValueError(f"{now} is no moment in UTC: the desk's day is kept in UTC alone")
    known, seen, unseen = UNASKED, None, None  #: the look, or the error that it failed with
    try:
        known = gateway.known(now, door=desk.door)
        try:
            seen = watch.look(
                desk.root,
                desk.hot,
                desk.held(now.date())[0],
                now,
                None,  #: no door to his phone yet: what the look owes him is sent by _say
                door=lambda: _paper(desk, _listed(desk, now), now),
            )
        except Exception as failed:  # noqa: BLE001 - no round goes unseen; the rest is done
            unseen = failed
        if known:
            _work(desk, now, seen)
            messenger.rounded(desk.root, now)
        if unseen:
            raise unseen
    except Exception as fault:
        kind = type(fault).__name__
        _note(desk.root, now, f"{TROUBLE} {kind}", FAILED.format(kind, fault, _where(fault)))
        raise
    finally:
        _say(desk, now, known, seen.owed if seen else None)


if __name__ == "__main__":
    from desk import command  #: the command line's home; it imports this module, so only here

    sys.exit(command.main(sys.argv[1:]))
