"""running - THE DESK UNATTENDED, AND RECOVERED AFTER A RESTART. One step (`step`) does
whatever the desk owes at the moment it is given, each thing once; whoever keeps the desk
alive asks for a step every few minutes. A step remembers nothing: what is done is on the
records, what is not is done by the next, so a desk that died restarts by a step.

What a step owes, in this order, and only of a gateway that says it is ready:
- THE LEDGER brought up to date with the broker's fills, at each step while a market is open.
- THE KILL SWITCH'S DRILL (`_drill`), once a day (UTC): no order goes on a day it failed.
- THE DAY'S CHECK (clearance.check), from the hour he wakes, before each round and record.
  What it names is put right (`recover`) and checked again; not clean, no order goes.
- THE DAY'S ORDERS (desk/rounds.py), one round for each venue while it trades, on the bars
  saved before today; the send path asks the broker of every order first, so a round begun
  twice sends nothing twice. A store fault in one market's round is told after the others.
- THE INTRADAY ROUNDS (desk/bar_rounds.py), after the day's own, by the same check and gate;
  with ZOO_ON the zoo's rules too, one share each: a MACHINERY TEST, NOT EVIDENCE (CANON B6).
- THE DAY'S RECORD (day.publish), once every market that traded has its closes kept
  (keeper.HELD) and the price store has readied the day; a missed session gets its own first.
- HIS MESSAGES (`_say`), last, a few seconds for them all: no trading waits on one. One his
  phone did not take fails no step: it waits on the delivery record, goes at a later step, is
  named on the desk's record (WAITED) and counted in the evening message.
"""

from __future__ import annotations

import sqlite3
import sys
from collections.abc import Callable, Collection, Mapping, Sequence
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
    rsi_alarm,
    venues,
    watch,
)
from desk.book import Switch
from desk.gateway import Known, State
from desk.lines import TRADED
from desk.listing import Listing, Unlisted
from desk.messenger_parts import DOOR_SECONDS, Patience
from desk.running_notes import (
    DAY,
    RECOVERED,
    TROUBLE,
    UNCLEAN,
    VENUES,
    ZOO_NOTE,
    Desk,
    _note,
    notes,
)
from desk.running_parts import PUT_RIGHT, order_test_leftovers, unrested
from desk.running_parts import recover as recover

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
NOT_READIED = (
    "today's record waits: the price store has not readied the day yet, so the rounds run and "
    "the record is made at the first step after it does: {}"
)
WAITED = "waited"  #: a message his phone did not take, once a day each: counted, never itself told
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
            desk.held(today + DAY)
        except keeper.Stale as unready:
            _note(root, now, f"{TROUBLE} not readied", NOT_READIED.format(unready))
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


def _listed_or_flat(desk: Desk, now: datetime) -> dict[str, Listing | Unlisted]:
    """The listings; if they cannot be read, go flat's halt is still called, nothing is sold."""
    try:
        return _listed(desk, now)
    except Exception:  #: the fault is the step's own, raised once the halt stands
        goflat.step(desk.root, _paper(desk, {}, now), desk.room, now, sell=False)
        raise


def _made(rounds_: Sequence[Callable[[], object]]) -> sqlite3.Error | None:
    """Each round in turn; a store fault is returned to be told, a lost link raises."""
    stuck = None
    for made in rounds_:
        try:
            made()
        except sqlite3.Error as failed:
            stuck = stuck or failed
    return stuck


def _work(desk: Desk, now: datetime, seen: watch.Look | None) -> None:
    """What a step owes of a ready gateway, in the module's order; the paper account is asked
    only when something is owed. Each round and record has the check before it, the drill first."""
    root = desk.root
    due, owed = rounds._pending(root, now, seen), _owed(desk, now)
    last = clearance.checks(root)[-1:]
    checked = bool(last) and last[0].at.date() == now.date() and last[0].found is not None
    checked = checked and not unrested(root, last[0])  #: a line left under no stop: tried again
    awake = venues.uk_time(now).time() >= gateway.WAKES
    live = rounds._pending(root, now, seen, False) if bar_rounds._rules(desk) else []
    again = rounds._again(root, now, seen)
    check = bool(due or owed or live or again) or (awake and not checked)
    if not (check or owed or any(venues.open_at(venue, now) for venue in VENUES)):
        return
    broker = _paper(desk, listings := _listed_or_flat(desk, now), now)
    bar = placing.Paper(listings, root, lambda: now, desk.door, within=True)  #: R-RUNNER-468
    sound = False  #: a step whose record or drill failed halts buying but sells nothing
    try:
        _collect(desk, broker, now)
        _stand(root, broker, now)
        sound = True
        if check and not _clean(desk, broker, listings, now):
            due, live, again = [], [], {}
    finally:  #: a check that raises never holds back go flat's halt; its sales are refused
        if sold := goflat.step(root, broker, desk.room, now, sell=sound):
            _note(root, now, "go flat", f"{goflat.state(root)}: {'; '.join(sold)}")
    placed: list[book.Sent] = []  #: the step's one round list: at most paper.MAX_ORDERS sends
    stuck = _made(
        [partial(rounds._round, desk, broker, v, now, step=placed) for v in due]
        + [partial(rounds._round, desk, broker, v, now, s, placed) for v, s in again.items()]
        + [partial(bar_rounds._intraday, desk, bar, v, now, placed) for v in live]
    )
    for on in owed:  #: a missed session's rates are kept first, as its own day would have
        book.record_rates(root, on, desk.rates(on))
        day.publish(root, desk.held(on + DAY)[0], broker, desk.room, on)
    if stuck:
        raise stuck


def _alarms(
    desk: Desk, now: datetime, owed: Mapping[str, str]
) -> tuple[dict[str, str], dict[str, str]]:
    """The crash watch's messages and, in his waking hours, each thing the desk did in the last
    day (notes), all put on the delivery record as asked; given back, name to words, those no
    door has taken, of earlier days too: late, never dropped."""
    root, done, fresh = desk.root, set[str](), dict(owed)
    if gateway.WAKES <= venues.uk_time(now).time() < messenger.SLEEPS:
        for note in (n for n in notes(root) if n.what.split()[0] not in (ZOO_NOTE, WAITED)):
            done.add(name := f"{note.what} {note.at:%Y-%m-%d %H:%M:%S}")
            if now - note.at < DAY:
                fresh.setdefault(name, note.words)
    messenger.ask(root, now, fresh)
    left = messenger.waiting(root, now - messenger.STILL_OWED)
    watched = {name: words for name, words in left.items() if name.startswith("watch ")}
    return watched, {name: words for name, words in left.items() if name in done}


def _say(desk: Desk, now: datetime, known: Known, owed: Mapping[str, str] | None = None) -> None:
    """Everything he is owed at a moment, each under its own name and so once: a gateway that
    is his to look at and the crash watch's word (owed), at any hour; the morning and evening
    message; each fill of today (messenger.fills); and, in his waking hours, his weekly login's
    reminder and what the desk did (_alarms). One his phone does not take waits, and is noted."""
    root, local, patience = desk.root, venues.uk_time(now), Patience(DOOR_SECONDS)
    post = patience(desk.post)
    watched, did = _alarms(desk, now, owed or {})
    late = {n.what for n in notes(root) if n.what.startswith(WAITED) and n.at.date() == now.date()}
    told: list[Callable[[], object]] = [
        *(partial(messenger.send, root, now, name, words, post) for name, words in watched.items()),
        partial(messenger.morning, root, now, known, post, desk.room.capital),
        partial(messenger.idle, root, now, post),
        partial(messenger.fills, root, now, post),
        partial(messenger.evening, root, now, known, post, len(late)),
    ]
    if known.state is State.HIS:
        gate = f"gateway {local - timedelta(hours=gateway.WAKES.hour):%Y-%m-%d}"
        told.insert(0, partial(messenger.send, root, now, gate, known.words, post))
    if gateway.WAKES <= local.time() < messenger.SLEEPS:
        told.append(partial(messenger.remind, root, now, post))
    told += [partial(messenger.send, root, now, name, words, post) for name, words in did.items()]
    told += [partial(messenger.summary, root, now, patience(desk.mail))] if desk.mail else []
    faults: list[Exception] = []  #: one that cannot be made or sent holds back no other
    for tell in (t for t in told if sum(isinstance(f, messenger.Undelivered) for f in faults) < 2):
        try:  #: a door shut twice is knocked on no more
            tell()
        except (OSError, ValueError, sqlite3.Error, messenger.Undelivered) as fault:
            faults.append(fault)
    try:
        rsi_alarm.tell(root, desk.hot, now, post)
    except (OSError, ValueError, sqlite3.Error, messenger.Undelivered) as refused:  # a shut door
        _note(root, now, f"{TROUBLE} rsi alarm", f"the RSI alarms were not told: {refused}")
    _raise_or_note(root, now, faults, late)


def _raise_or_note(
    root: Path, now: datetime, faults: Sequence[Exception], late: Collection[str]
) -> None:
    """A message that could not be made, or a door with no key, is an error raised. One his phone
    did not take is none: each still waiting is noted by name, the day's first time (late)."""
    for fault in faults:
        if not isinstance(fault, messenger.Undelivered) or messenger.UNSET in str(fault):
            raise fault
    for name in messenger.waiting(root, now):
        if (what := f"{WAITED} {name}") not in late:
            why = str(faults[0]) if faults else "his phone did not take it"
            _note(root, now, what, f"kept, and sent at a later step: {why}")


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
    whatever is owed is done (_work). A step that fails goes on the record, the day's first,
    and the error is raised all the same. Done or failed, he is then told all he is owed (_say),
    the look's own messages among them: none is sent before the trading is done."""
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
