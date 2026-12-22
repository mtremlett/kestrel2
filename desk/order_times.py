"""order_times - WHEN THE BROKER DID WHAT WITH AN ORDER AT THE MARKET: when each order the desk
sends was sent, first reported PreSubmitted or Submitted, filled (each fill, its size) and
cancelled, UTC to the millisecond, a row an event in `order_times.csv` under the desk's root
(paper.FILL_SECONDS is set from it), the broker's own words beside it in `order_words.csv`. Read
off the messages the desk already reads: the wire is watched, nothing is asked."""

from __future__ import annotations

import csv
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO, NamedTuple

from desk import paper, reports

TIMES, WORDS = "order_times.csv", "order_words.csv"  #: WORDS: each new state, why held, news
COLUMNS = ("order_id", "event", "at", "shares")
FILLED_SHARES = 19  #: where a fill message names its size


class Times:
    """One order's events, as they happen. Rows: (event, UTC moment, shares or an empty word)."""

    def __init__(self, clock: Callable[[], datetime], client: int) -> None:
        self._clock, self._client = clock, str(client)
        self._number: str | None = None
        self.rows = list[tuple[str, str, str]]()
        self.words = dict[str, str]()  #: what the broker said while it was at the market: when

    def note(self, event: str, shares: str = "") -> None:
        """Take down an event at this moment."""
        self.rows.append((event, self._clock().isoformat(timespec="milliseconds"), shares))

    def sent(self, number: str) -> None:
        """The order goes now, under this number at the gateway: its messages are heeded."""
        self._number = number
        self.note("sent")

    def heed(self, fields: list[str]) -> None:
        """Take down what a message of the gateway says of the order, if it does."""
        if self._number is None:
            return
        news = fields[0] == paper.NEWS and fields[2:3] == [self._number]
        if news or fields[:2] == [paper.STATUS, self._number]:
            told = " ".join(fields[3:5] if news else fields[2:3] + fields[10:11]).strip()
            self.words.setdefault(told, self._clock().isoformat(timespec="milliseconds"))
        if fields[0] == paper.STATUS and len(fields) == 12 and fields[1] == self._number:
            first = all(event != "accepted" for event, _, _ in self.rows)
            if fields[9] == self._client and fields[2] in reports.HELD and first:
                self.note("accepted")
        elif fields[:2] == [paper.FILL, paper.UNASKED] and len(fields) == 31:
            if fields[2] == self._number:
                self.note("fill", fields[FILLED_SHARES])

    def watch(self, wire: BinaryIO) -> BinaryIO:
        """The wire, as it was, with each message heeded as it is read."""
        return _Watched(wire, self)  # type: ignore[return-value]  # reads only: all that is used

    def keep(self, root: Path, order_id: str) -> None:
        """Append the events to the day's record under the order's id; none, nothing."""
        path = root / TIMES
        fresh = not path.exists()
        with path.open("a", newline="", encoding="utf-8") as out:
            writer = csv.writer(out)
            if fresh:
                writer.writerow(COLUMNS)
            writer.writerows((order_id, *row) for row in self.rows)
        with (root / WORDS).open("a", newline="", encoding="utf-8") as out:
            csv.writer(out).writerows((order_id, at, said) for said, at in self.words.items())


class _Watched:
    """A wire whose messages are read alike (a length of four bytes, then the body) and
    heeded when whole."""

    def __init__(self, wire: BinaryIO, times: Times) -> None:
        self._wire, self._times, self._size = wire, times, 0

    def read(self, size: int = -1) -> bytes:
        data = self._wire.read(size)
        if self._size == 0:
            self._size = int.from_bytes(data, "big") if len(data) == 4 else 0
        else:
            self._size = 0
            if len(data) == size:
                self._times.heed(data.decode().split("\0")[:-1] or [""])
        return data


def _utc(path: Path, number: int, moment: str) -> datetime:
    """One row's moment as UTC; one that is no moment, or has no zone, is named by file and row."""
    try:
        at = datetime.fromisoformat(moment)
    except ValueError:
        raise ValueError(f"{path} row {number}: {moment!r} is no moment") from None
    if at.utcoffset() is None:
        raise ValueError(f"{path} row {number}: {moment!r} has no zone")
    return at.astimezone(UTC)


def _firsts(root: Path, *events: str) -> dict[str, dict[str, datetime]]:
    """Each event's earliest moment per order, UTC; one with none is absent. No record raises."""
    firsts: dict[str, dict[str, datetime]] = {event: {} for event in events}
    path = root / TIMES
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.reader(file)
        next(reader, None)
        for number, fields in enumerate(reader, 1):
            if len(fields) != len(COLUMNS):
                raise ValueError(
                    f"{path} row {number}: {len(fields)} fields, not {len(COLUMNS)}: {fields}"
                )
            order_id, event, moment, _ = fields
            if event in firsts:
                at = _utc(path, number, moment)
                kept = firsts[event]
                kept[order_id] = min(at, kept.get(order_id, at))
    return firsts


def first_fills(root: Path) -> dict[str, datetime]:
    """Each order's first fill moment, UTC; one with no fill is absent. No record raises."""
    return _firsts(root, "fill")["fill"]


class Waits(NamedTuple):
    """Seconds from sent to first fill for each filled order, and the orders never filled."""

    seconds: dict[str, float]
    unfilled: tuple[str, ...]


def waits(root: Path) -> Waits:
    """Each kept order's wait from sent to first fill, the unfilled named. No record raises."""
    found = _firsts(root, "sent", "fill")
    sent, filled = found["sent"], found["fill"]
    return Waits(
        {o: (filled[o] - sent[o]).total_seconds() for o in sent if o in filled},
        tuple(o for o in sent if o not in filled),
    )


def wordless(root: Path, since: datetime | None = None) -> tuple[str, ...]:
    """Each order sent (from SINCE, if given) and never filled with none of the broker's words kept
    beside it, in the order sent: a stall nobody can explain, named the day it happens. No times
    record raises; a day kept before the broker's words were (#6485) has none kept, so its unfilled
    are named."""
    found = _firsts(root, "sent", "fill")
    sent, filled = found["sent"], found["fill"]
    words = root / WORDS
    told = set[str]()
    if words.exists():
        with words.open(encoding="utf-8", newline="") as file:
            told = {fields[0] for fields in csv.reader(file) if fields}
    known = filled.keys() | told
    unsaid = (o for o in sent if o not in known and sent[o] >= (since or sent[o]))
    return tuple(sorted(unsaid, key=sent.__getitem__))
