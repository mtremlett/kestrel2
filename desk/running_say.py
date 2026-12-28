"""running_say - WHAT A STEP TELLS HIM, after its trading (desk/running.py) and in a few seconds
for it all: no message holds or fails a step. One his phone did not take waits on the delivery
record and goes at a later step; it is noted by name (WAITED) and counted in the evening message.
One whose call was cut short may have arrived: an alarm repeats at once, saying so, any other
waits an hour (messenger.send). Alarms of days gone by, never taken, go as one line (OLDER)."""

from __future__ import annotations

import csv
import sqlite3
from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path

from desk import (
    book,
    book_parts2,
    gateway,
    intraday,
    keeper,
    messenger,
    rsi_alarm,
    trade_review,
    venues,
)
from desk.book_fills import _priced
from desk.broker import Fill
from desk.gateway import Known, State
from desk.messenger_parts import DOOR_SECONDS, SUMMARY_SECONDS, Mail, Patience, Unsure
from desk.orders import pennies
from desk.running_notes import DAY, RECOVERED, TROUBLE, UNCLEAN, ZOO_NOTE, Desk, Note, _note, notes
from desk.trade_review import ClosedTrade

Tell = Callable[[], object]  #: one message, sent when called
COMMIT_NOTE = "traded on commit"  #: kept whole on the record, told to him short and in words
WAITED = "waited"  #: a message his phone did not take, once a day each: counted, never itself told
WATCH_WORD = "watch"  #: the first word of each of the crash watch's messages
#: The first word of each alarm: the market's, a stop's, or the book differing from the broker's.
ALARMS = (
    WATCH_WORD,
    UNCLEAN,
    TROUBLE,
    RECOVERED,
    "stop-refused",
    "disagree",
    "gap",
    "stranger",
    "halt",
)
OLDER = "older"  #: the name, before its day, of the one line for alarms of the days before it
OLDER_SAID = "📭 {} older message{} never delivered, from {:%a %d %b}: see the record"


def _owed(
    root: Path,
    now: datetime,
    owed: Mapping[str, str],
    post: messenger.Post,
    did: Sequence[Note] | None,
) -> tuple[list[Tell], list[Tell]]:
    """The crash watch's messages; and, in his waking hours, each thing the desk did in the last
    day (did; None when its record cannot be read: the watch's alone), after one line for all of
    either still untaken from the days before today and in no such line he has had. Today's are
    put on the record as asked before any is sent."""
    done, fresh = set[str](), dict(owed)
    awake = gateway.WAKES <= venues.uk_time(now).time() < messenger.SLEEPS
    if told := awake and did is not None:
        past = {a.name for a in messenger.waiting(root) if a.at.date() < now.date()}
        for note in (n for n in did or () if n.what.split()[0] not in (ZOO_NOTE, WAITED)):
            done.add(name := f"{note.what} {note.at:%Y-%m-%d %H:%M:%S}")
            if now - note.at < DAY and name not in past:
                words = (
                    f"commit {note.words[:10]} is on main"
                    if note.what == COMMIT_NOTE
                    else note.words
                )
                fresh.setdefault(name, words)
    messenger.ask(root, now, fresh)
    left = [a for a in messenger.waiting(root) if a.name in done or a.name.split()[0] == WATCH_WORD]
    lines = [d.at for d in messenger.deliveries(root) if d.name.split()[0] == OLDER]
    old = [a.at for a in left if a.at.date() < now.date() and all(a.at >= at for at in lines)]
    first, then = list[Tell](), list[Tell]()
    if old and told:
        words = OLDER_SAID.format(len(old), " was" if len(old) == 1 else "s were", min(old))
        then.append(partial(messenger.send, root, now, f"{OLDER} {now.date()}", words, post))
    for asked in (a for a in left if a.at.date() == now.date()):
        kind = asked.name.split()[0]
        send = partial(messenger.send, root, now, asked.name, asked.text, post, kind in ALARMS)
        (first if kind == WATCH_WORD else then).append(send)
    return first, then


def _shut(fault: Exception) -> bool:
    """Whether a fault says the door is shut: one message that may have arrived does not."""
    return isinstance(fault, messenger.Undelivered) and not isinstance(fault, Unsure)


def _say(desk: Desk, now: datetime, known: Known, owed: Mapping[str, str] | None = None) -> None:
    """Everything he is owed at a moment, each under its own name and so once: a gateway that
    is his to look at and the crash watch's word (owed), at any hour; the morning and evening
    message; each fill of today (messenger.fills); and, in his waking hours, his weekly login's
    reminder and what the desk did (_owed). One his phone does not take waits, and is noted."""
    root, local, patience = desk.root, venues.uk_time(now), Patience(DOOR_SECONDS)
    post = patience(desk.post)
    faults: list[Exception] = []  #: one that cannot be made or sent holds back no other
    kept: Sequence[Note] | None = None
    try:
        kept = notes(root)
    except (OSError, ValueError, csv.Error) as unread:  #: raised once the rest is told
        faults.append(unread)
    watched, did = _owed(root, now, owed or {}, post, kept)
    late = {n.what for n in kept or () if n.what.startswith(WAITED) and n.at.date() == now.date()}
    told: list[Tell] = [
        *watched,
        partial(messenger.morning, root, now, known, post, desk.room.capital),
        partial(messenger.idle, root, now, post),
        partial(messenger.fills, root, now, post),
        partial(messenger.evening, root, now, known, post, len(late)),
        partial(messenger.lost, root, now, post),
    ]
    if known.state is State.HIS:
        gate = f"gateway {local - timedelta(hours=gateway.WAKES.hour):%Y-%m-%d}"
        told.insert(0, partial(messenger.send, root, now, gate, known.words, post))
    if gateway.WAKES <= local.time() < messenger.SLEEPS:
        told.append(partial(messenger.remind, root, now, post))
    told.append(partial(_closed_review, desk, now, post))
    told.append(partial(_soak_day, root, now, post))
    told += did
    for tell in (t for t in told if sum(map(_shut, faults)) < 2):
        try:  #: a door shut twice is knocked on no more
            tell()
        except (OSError, ValueError, sqlite3.Error, messenger.Undelivered) as fault:
            faults.append(fault)
    try:
        rsi_alarm.tell(root, desk.hot, now, post)
    except (OSError, ValueError, sqlite3.Error, messenger.Undelivered) as refused:  # a shut door
        _note(root, now, f"{TROUBLE} rsi alarm", f"the RSI alarms were not told: {refused}")
    if desk.mail:
        _mail_summary(root, now, desk.mail, faults)
    _raise_or_note(root, now, faults)


def _soaks(order_id: str) -> str:
    """The intraday soak rule (intraday.ZOO_RULES) whose order this is, or "" for any other."""
    name = "".join(order_id.split("-")[1:2])
    return name if name in intraday.ZOO_RULES else ""


def _soak_day(root: Path, now: datetime, post: messenger.Post) -> None:
    """THE SOAK'S DAY, told once when every market its trades of today were in has shut: a
    machinery test's whole cost, the stamp duty within it, and each line a soak rule still
    holds. A day with no soak trade says nothing."""
    today, ledger = venues.uk_time(now).date(), book.fills(root)
    dealt = [f for f in ledger if f.day == today and _soaks(f.order_id)]
    if not dealt:
        return
    lines = intraday.zoo_lines()
    price = _priced(root, lines, dealt)  #: a line not the soak's is refused, and heard
    venue = {line.symbol: line.venue for line in lines}
    if any(now < venues.hours(venue[f.symbol], today).auction for f in dealt):
        return
    costs = [p[1] if (p := price(f, abs(f.quantity))) else None for f in dealt]
    cost = "cost and stamp duty not known: a rate is owed"
    if all(costs):
        total = pennies(sum((c.total for c in costs if c), Decimal(0)))
        duty = pennies(sum((c.uk_taxes for c in costs if c), Decimal(0)))
        cost = f"cost £{total}, stamp duty {f'£{duty}' if duty else 'nil'}"
    used = len({_soaks(f.order_id) for f in dealt})
    head = f"🧪 Machinery test, not evidence. Soak strategies traded: {used}; {cost}; "
    messenger.send(root, now, f"soak {today}", head + _unsold(root, ledger, 199 - len(head)), post)


def _unsold(root: Path, ledger: Sequence[Fill], room: int) -> str:
    """Each line a soak rule bought and has not sold, with the rule, as many as fit in room and
    the rest counted; "all flat" for none. A line the book holds none of (go flat's) is sold."""
    net = dict[tuple[str, str], int]()
    for f in ledger:
        if name := _soaks(f.order_id):
            net[f.symbol, name] = net.get((f.symbol, name), 0) + f.quantity
    book_holds = book.positions(root)
    held = [f"{line} ({name})" for (line, name), n in net.items() if n > 0 and line in book_holds]
    if not held:
        return "all flat"
    for shown in range(len(held), -1, -1):
        more = f" +{len(held) - shown} more held" if shown < len(held) else ""
        words = f"not sold: {', '.join(held[:shown])}{more}"
        if len(words) <= room:
            break
    return words


def _ruled_day(order_id: str) -> date | None:
    """The day an order's own name carries (YYYYMMDD first), or None when it holds none."""
    try:
        return datetime.strptime(order_id[:8], "%Y%m%d").date()
    except ValueError:
        return None


def _kept_rule(root: Path, sale: Fill, buy: Fill, start: date, today: date) -> str:
    """The trade's days and size judged by trade_review: rules kept, or broken with each cause;
    a day or size the rule did not leave is told as not known, never as kept."""
    entry, exit_ = _ruled_day(buy.order_id), _ruled_day(sale.order_id)
    row = book_parts2._sizes(root).get(buy.order_id)
    if entry is None or exit_ is None or row is None or not row[1].isdigit():
        return "its rule's days and size are not known"
    trade = ClosedTrade(
        buy.symbol, entry, start, exit_, today, int(row[1]), buy.quantity,
        Decimal(0), Decimal(0), Decimal(0), Decimal(0), Decimal(0),
    )  # fmt: skip
    return trade_review.told(trade_review.review(trade)).split(": ", 1)[1]


def _closed_review(desk: Desk, now: datetime, post: messenger.Post) -> None:
    """One message for each trade closed today: the lowest and highest price it stood at from the
    day it was bought to the day it was sold, read from the daily bars once its venue has shut and
    the bar of the day of the sale is in (held is every line's saved bars, held or not). Each goes
    under its own name (the sale's id), so once; read as a tell, so a fault is the step's, not
    the others' lost."""
    today = venues.uk_time(now).date()
    shares, opened, buys = dict[str, int](), dict[str, date](), dict[str, Fill]()
    for fill in book.fills(desk.root):
        before = shares.get(fill.symbol, 0)
        if before <= 0:
            opened[fill.symbol], buys[fill.symbol] = fill.day, fill
        shares[fill.symbol] = before + fill.quantity
        if not (before > 0 >= shares[fill.symbol] and fill.day == today):
            continue
        try:  #: asked as the day's record asks (desk/running.py): the door gives days before
            lines = {k.symbol: (k, v) for k, v in desk.held(today + DAY)[0].items()}
        except keeper.Stale:
            return  #: the closes are not yet held: the day's record notes it; reviews wait
        if fill.symbol not in lines:
            continue  #: no saved bars for it: nothing to review from, so nothing is told
        line, series = lines[fill.symbol]
        start = opened[fill.symbol]
        seen = [b for b in series if start <= b.day <= today]
        held = now >= venues.hours(line.venue, today).auction + keeper.HELD
        if not held or not any(b.day == today for b in seen):
            continue  #: waits at a later step for today's whole bar: told once, never revised
        words = f"lowest {min(b.low for b in seen)}, highest {max(b.high for b in seen)}"
        words += "; " + _kept_rule(desk.root, fill, buys[fill.symbol], start, today)
        text = f"🔎 {fill.symbol} closed, bought {start:%d %b}, sold {today:%d %b}: {words}"
        name = f"review {fill.symbol} {book._revision(fill.execution_id)[0]}"
        messenger.send(desk.root, now, name, text, post)


def _mail_summary(root: Path, now: datetime, mail: Mail, faults: list[Exception]) -> None:
    """The daily summary email, in seconds of its own: a phone that hangs never costs it, and it
    goes from the evening's hour, when no market is open. One refused is noted, once a day, and
    goes at a later step."""
    try:
        messenger.summary(root, now, Patience(SUMMARY_SECONDS)(mail))
    except messenger.Undelivered as refused:
        _once(root, now, f"{WAITED} summary", f"the summary email waits: {refused}")
    except (OSError, ValueError, sqlite3.Error) as fault:
        faults.append(fault)


def _once(root: Path, now: datetime, what: str, words: str) -> None:
    """A note kept once a day under its name."""
    if not any((n.what, n.at.date()) == (what, now.date()) for n in notes(root)):
        _note(root, now, what, words)


def note_waiting(root: Path, now: datetime, why: str) -> None:
    """Each message asked for at this moment that no door took, noted by name once a day."""
    for asked in (a for a in messenger.waiting(root) if a.at == now):
        cut = "it may have arrived, its call cut short"
        _once(root, now, f"{WAITED} {asked.name}", cut if asked.cut else why)


def _raise_or_note(root: Path, now: datetime, faults: Sequence[Exception]) -> None:
    """A message that could not be made, or a door with no key, is an error raised. One his phone
    did not take is none: each still waiting is noted by name, the day's first time."""
    for fault in faults:
        if not isinstance(fault, messenger.Undelivered) or messenger.UNSET in str(fault):
            raise fault
    why = f"sent at a later step: {faults[-1] if faults else 'his phone did not take it'}"
    note_waiting(root, now, why)
