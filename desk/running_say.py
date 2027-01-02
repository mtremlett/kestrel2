"""running_say - WHAT A STEP TELLS HIM, after its trading (desk/running.py) and in a few seconds
for it all: no message holds or fails a step. One his phone did not take waits on the delivery
record and goes at a later step; it is noted by name (WAITED) and counted in the evening message.
One whose call was cut short may have arrived: an alarm repeats at once, saying so, any other
waits an hour (messenger.send). Alarms of days gone by, never taken, go as one line (OLDER)."""

from __future__ import annotations

import csv
import sqlite3
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timedelta
from functools import partial
from pathlib import Path

from desk import (
    answers_start,
    day,
    gateway,
    messenger,
    order_test_week,
    paper,
    rsi_alarm,
    running_reviews,
    soak_record,
    venues,
)
from desk.gateway import Known, State
from desk.messenger_parts import DOOR_SECONDS, SUMMARY_SECONDS, Mail, Patience, Unsure
from desk.running_notes import DAY, RECOVERED, TROUBLE, UNCLEAN, ZOO_NOTE, Desk, Note, _note, notes

Tell = Callable[[], object]  #: one message, sent when called
COMMIT_NOTE = "traded on commit"  #: each code kept whole on the record
CODE_SAID = "The desk's code for the day is checked, with no file changed"  #: once a day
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
DROPPED_LINK = ("Disconnected", "Timeout", "Connection")  #: an error so named: the link dropped
#: Why a day is not on record, by how its error's name begins: the first that fits. "" fits all.
WHY = (
    (paper.SecondLogin.__name__, paper.Kind.SECOND_LOGIN.value),
    (DROPPED_LINK, "the broker link dropped or fell silent"),
    ("", "a step of the desk failed"),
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
            code = note.what == COMMIT_NOTE
            stamp = "%Y-%m-%d" if code else "%Y-%m-%d %H:%M:%S"  #: the code: one name a day
            done.add(name := f"{note.what} {note.at.strftime(stamp)}")
            if now - note.at < DAY and name not in past:
                fresh.setdefault(name, CODE_SAID if code else note.words)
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


def _unrecorded(root: Path, now: datetime, post: messenger.Post) -> None:
    """Once the evening message has gone with no record of today: why, from the failed steps on
    record (running.step notes each as TROUBLE and its error's name), never the error's text."""
    local = venues.uk_time(now)
    today, sent = local.date(), {d.name for d in messenger.deliveries(root)}
    if local.time() >= messenger.SLEEPS or f"{messenger.EVENING.name} {today}" not in sent:
        return
    if any(r.day == today for r in day.records(root)[-1:]):
        return
    failed = [n.what.split() for n in notes(root) if n.at.date() == now.date()]
    errors = [w[1] for w in failed if w[0] == TROUBLE and w[1][:1].isupper()]
    met = {next(said for begins, said in WHY if error.startswith(begins)) for error in errors}
    if met:
        why = " and ".join(said for _, said in WHY if said in met)
        said = f"📅 Why today is not on record: {why}"
        messenger.send(root, now, f"unrecorded {today}", said, post)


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
        partial(
            messenger.evening, root, now, known, post, len(late), running_reviews.opening(desk, now)
        ),
        partial(_unrecorded, root, now, post),
        partial(messenger.lost, root, now, post),
    ]
    if known.state is State.HIS:
        gate = f"gateway {local - timedelta(hours=gateway.WAKES.hour):%Y-%m-%d}"
        told.insert(0, partial(messenger.send, root, now, gate, known.words, post))
    if gateway.WAKES <= local.time() < messenger.SLEEPS:
        told.append(partial(messenger.remind, root, now, post))
    told.append(partial(running_reviews.closed_review, desk, now, post))
    told.append(partial(running_reviews.soak_day, root, now, post))
    told.append(partial(order_test_week.tell, root, now, post))
    told.append(partial(running_reviews.soak_ran, root, now, post))
    told.append(partial(soak_record.tell_late, root, now, post))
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
    answers_start.evening(desk, now)
    _raise_or_note(root, now, faults)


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
