"""running_notes - WHAT THE DESK UNATTENDED IS GIVEN, AND ITS RECORD. The `Desk` a step is
given beside the moment (its records, its doors out), and the record of each thing it did
(`notes`, kept by `_note`): read by the step, its rounds and his messages alike."""

from __future__ import annotations

import csv
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

from desk import book, intraday, messenger, paper
from desk.lines import Line
from desk.messenger_parts import Mail
from desk.orders import REAL_MONEY_LINES, Settings
from desk.store import Bar

NOTES, HEAD = "running.csv", ("at", "what", "words")
VENUES = {"LSE": "London", "US": "New York"}  #: each venue of the desk's lines, as he is told it
DAY, HOUR = timedelta(days=1), timedelta(hours=1)
ORDERS, RECOVERED, UNCLEAN, TROUBLE = "orders {}", "recovered", "unclean", "trouble"
ONCE = (UNCLEAN, TROUBLE)  #: told once a day, the first: of a failure, the first of its kind
ZOO_NOTE = "zoo"  #: the name the zoo's notes are kept under: told in the hourly message alone
MACHINERY = "MACHINERY TEST, NOT EVIDENCE OF AN EDGE"  #: said of every zoo order, never a verdict
SOAK_ON = "intraday-soak-on-paper"  #: this file in the desk's root: the intraday soak runs
Rules = Mapping[str, Callable[[], intraday.IntradayRule]]
Saved = tuple[Mapping[Line, Sequence[Bar]], Collection[str]]  #: bars by line; who is parked


def soaking(root: Path, rules: Rules) -> Rules:
    """The rules given, and the intraday soak's machinery tests if its own switch is on."""
    return {**rules, **intraday.ZOO_RULES} if (root / SOAK_ON).exists() else rules


@dataclass(frozen=True)
class Desk:
    """All a step is given beside the moment: the desk's records, and its doors out."""

    root: Path  #: where the ledger, the checks, the switch, the records and the messages are
    room: Settings  #: past any door but the paper one, held to REAL_MONEY_LINES lines
    post: messenger.Post  #: the door to his phone
    #: A day's pounds per unit of each currency: the same answer at every asking.
    rates: Callable[[date], Mapping[str, Decimal]]
    #: The fast store of five-minute bars for the crash watch, and the one door to the daily
    #: bars, as last kept by the store's keeper (no archive is asked at a step).
    hot: Path
    held: Callable[[date], Saved]
    door: paper.Door  #: who the desk is at the paper Gateway
    mail: Mail | None = None  #: the email door, if his SMTP_ settings are set
    #: The intraday rules the desk may trade, as `intraday.RULES`: none until one passes the ladder.
    rules: Rules = field(default_factory=lambda: intraday.RULES)
    #: The lines a bar is owed for at a moment, asked of the broker as an intraday round begins
    #: (keeper_live.asked_for_round): the moment it ended, and each line not given, in words.
    #: None (a pretend day): nothing is asked, and the round is judged at its own moment.
    fresh: Callable[[Callable[[datetime], list[Line]]], tuple[datetime, list[str]]] | None = None
    clock: Callable[[], datetime] | None = None  #: the time now; None (a pretend day): the step's
    zoo: bool = False  #: whether the zoo's rules trade on paper too (ZOO_ON): OFF unless set

    def __post_init__(self) -> None:
        """A day's rates are fixed at their first record: later steps price at the kept ones.
        A door that is not the paper Gateway's own is real money (command.on_paper), whose room
        holds five lines whatever it was given: twenty is paper's alone (his 27 Dec)."""
        if type(self.door) is not paper.Door:
            lines = min(self.room.lines, REAL_MONEY_LINES)
            object.__setattr__(self, "room", replace(self.room, lines=lines))
        fetch, root = self.rates, self.root

        def first(day: date) -> Mapping[str, Decimal]:
            kept = {c: r for (d, c), r in book.rates_kept(root).items() if d == day}
            return kept or fetch(day)

        object.__setattr__(self, "rates", first)


class Note(NamedTuple):
    """One thing the desk did unattended, as its record keeps it and as he is told it."""

    at: datetime
    what: str
    words: str


def notes(root: Path) -> tuple[Note, ...]:
    """What the desk did unattended, oldest first. A file there that is not this record is
    an error, never a day on which nothing was done."""
    path = root / NOTES
    if not path.exists():
        return ()
    with path.open(newline="", encoding="utf-8") as kept:
        rows = list(csv.reader(kept))
    if rows[:1] != [list(HEAD)]:
        raise ValueError(f"{path}: not the record of what the desk did, so nothing is done")
    for number, row in enumerate(rows[1:], start=2):
        if len(row) != len(HEAD):
            raise ValueError(
                f"{path}: row {number} has {len(row)} fields, not {len(HEAD)}: cut short?"
            )
    return tuple(Note(datetime.fromisoformat(at), what, words) for at, what, words in rows[1:])


def _note(root: Path, now: datetime, what: str, words: str) -> None:
    """Keep one thing done, added to the record, never rewriting it; of those told once a day
    (ONCE), the first alone; a put-right the day's last already said, not
    again. The header is written only when the file is new."""
    path = root / NOTES
    today = [n for n in notes(root) if (n.what, n.at.date()) == (what, now.date())]
    if what.split()[0] in ONCE and today:
        return
    named_for_today = now.date().isoformat() in what  #: a note of this day, by its name
    if (what == RECOVERED or named_for_today) and today and today[-1].words == words:
        return  #: the same put-right, or the same day's words, again
    if path.exists():
        with path.open(newline="", encoding="utf-8") as kept:
            if next(csv.reader(kept), None) != list(HEAD):
                raise ValueError(f"{path}: not the record of what the desk did, so nothing is done")
        rows = [(now.isoformat(), what, words)]
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        rows = [HEAD, (now.isoformat(), what, words)]
    with path.open("a", newline="", encoding="utf-8") as out:
        csv.writer(out).writerows(rows)
