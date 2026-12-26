"""quality_kinds - the kinds of finding the data quality monitor makes, in one closed list, and
what follows from each (asked of a source, quiet, the word it wakes by): no reader searches a
finding's sentence for what to do (failure pattern 8)."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from datetime import date, datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import NamedTuple, Protocol, TypeGuard

from desk import venues
from desk.keeper_receipt import RECEIPTS
from desk.lines import STUDIED, TRADED, WATCHED, Line


class Kind(Enum):
    """The closed list of what a finding of the monitor can be; `TREAT` says what follows."""

    FRESH = "fresh"
    GAP = "gap"
    STALE = "stale"
    OUTAGE = "outage hole"
    HOLE = "other hole"
    FAULT = "fault"
    BROKER_DOWN = "broker down"
    BROKER_RESTART = "broker in its own restart"
    EMPTIED = "answered empty today"
    NO_TRADE = "every source answered empty"


class Treat(NamedTuple):
    """What follows from a kind: asked of a source, quiet (no alarm, exit 0), its word, and
    whether it is green (the job's and the record's exit 0 but for a quiet restart)."""

    asked: bool
    quiet: bool
    label: str
    green: bool = False


TREAT = {
    Kind.FRESH: Treat(False, False, "none", True),
    Kind.GAP: Treat(True, False, "gap"),
    Kind.STALE: Treat(True, False, "stale"),
    Kind.OUTAGE: Treat(True, False, "hole"),
    Kind.HOLE: Treat(False, False, "hole"),
    Kind.FAULT: Treat(False, False, "source"),
    Kind.BROKER_DOWN: Treat(False, False, "unknown"),
    Kind.BROKER_RESTART: Treat(False, True, "unknown"),
    Kind.EMPTIED: Treat(False, False, "unknown"),
    Kind.NO_TRADE: Treat(False, False, "none", True),
}


class Finding(str):
    """A finding's words, its kind and its day beside them; equal to its words, read by those."""

    kind: Kind
    first: date | None  #: the day to ask from: the first day at fault, or the last day held

    def __new__(cls, words: str, kind: Kind, first: date | None = None) -> Finding:
        """The words, holding the kind and the day."""
        held = super().__new__(cls, words)
        held.kind, held.first = kind, first
        return held


def faulty(why: Finding | None) -> TypeGuard[Finding]:
    """Whether a cell's finding counts against it: one there, of a kind not green (NO TRADE)."""
    return why is not None and not TREAT[why.kind].green


def kind(why: Finding) -> str:
    """The kind of a red cell for the greenkeeper (`quality.kind`): its word from the table."""
    return TREAT[why.kind].label


UNPRICED_SESSIONS = (
    3  #: sessions of its venue a line only studied may go unpriced before it is said apart
)
GOLDEN = ("SPY", "QQQ", "VUAG", "IITU")  #: always green, or the table says why (his 22 Nov)


class Cell(Protocol):
    """One judged cell of the hover: its line, its span and why it is not fresh."""

    @property
    def line(self) -> Line:
        """The line judged."""
        ...

    @property
    def span(self) -> str:
        """The span judged."""
        ...

    @property
    def why(self) -> Finding | None:
        """Why the cell is not fresh, or None."""
        ...


def silent_lines(cells: Iterable[Cell], due: Callable[[Line], date]) -> dict[str, date]:
    """The lines only studied (never traded, watched or golden) with no fresh cell, whose
    daily is UNPRICED_SESSIONS sessions of its venue behind: symbol -> its last day."""
    held, out = list(cells), {}  # symbol -> last day priced
    for c in held:
        line, why = c.line, c.why
        if c.span != "daily" or why is None or why.kind is not Kind.STALE or why.first is None:
            continue
        if line not in STUDIED or line in TRADED or line in WATCHED or line.symbol in GOLDEN:
            continue
        behind = venues.sessions(line.venue, why.first + timedelta(1), due(line))
        if len(behind) >= UNPRICED_SESSIONS and all(o.why for o in held if o.line == line):
            out[line.symbol] = why.first
    return out


def silent_words(apart: dict[str, date]) -> str:
    """The hover's words for the lines said apart, one by name with its last day."""
    return "".join(
        f"; {symbol} studied only, no source priced it since {last}, left out of the light"
        for symbol, last in sorted(apart.items())
    )


class Emptied(NamedTuple):
    """A venue whose five-minute round kept no line: since when, and the broker's words."""

    since: datetime
    venue: str
    why: str


ROUND = re.compile(r"(\w+): five-minute round: (\d+) of \d+ lines kept")
BROKER_WORDS = re.compile(r"refused by the broker \((.*?)\);")
FRESH = timedelta(minutes=30)  #: a round older than this says nothing of now


def emptied(home: Path, now: datetime) -> Emptied | None:
    """The venue whose newest five-minute round, in the keeper's receipt, kept no line (the latest
    such venue if several), and when its run of empty rounds began; None when every venue's newest
    round kept lines or none ran within FRESH. The day's file is streamed whole, so the run's start
    is never cut by a window; a round line in words it cannot read is a fault."""
    days = sorted((home / RECEIPTS).glob("*.jsonl"), reverse=True)[:1]
    state: dict[str, tuple[datetime, int, str, datetime]] = {}  # newest round and its run's start
    for row in days[0].open(encoding="utf-8") if days else []:
        try:
            call = json.loads(row)
        except json.JSONDecodeError:  # a row torn by a kill: the ones beside it speak
            continue
        at = datetime.fromisoformat(call["at"])
        for words in (w for w in call["done"] if "five-minute round" in w):
            if (m := ROUND.match(words)) is None:
                raise ValueError(f"receipt at {at.isoformat()}: round in words unread: {words!r}")
            why = BROKER_WORDS.search(words)
            run = state[m[1]][3] if m[1] in state and not int(m[2]) and not state[m[1]][1] else at
            state[m[1]] = (at, int(m[2]), why[1] if why else words, run)
    found = [
        Emptied(run, venue, said)
        for venue, (at, kept, said, run) in state.items()
        if not kept and now - at <= FRESH
    ]
    return max(found, key=lambda e: e.since) if found else None
