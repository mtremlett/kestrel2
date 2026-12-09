"""order_times - WHEN THE BROKER DID WHAT WITH AN ORDER AT THE MARKET: for each order the desk
sends, the moment it was sent, the moment the broker first reports it PreSubmitted or
Submitted, each fill's moment and size, and the moment the desk cancelled it, all UTC to the
millisecond. They are read off the messages the desk already reads (the wire is watched,
nothing is asked) and kept beside the day's orders, in `order_times.csv` under the desk's
root, one row per event under the order's id, so the wait an order is given
(paper.FILL_SECONDS) is set from them."""

from __future__ import annotations

import csv
import statistics
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO, NamedTuple

from desk import paper, reports

TIMES = "order_times.csv"
COLUMNS = ("order_id", "event", "at", "shares")
FILLED_SHARES = 19  #: where a fill message names its size


class Times:
    """The events of one order, as they happen: sent, accepted (the first time only), each
    fill, cancelled. Rows are (event, UTC moment, shares or an empty word)."""

    def __init__(self, clock: Callable[[], datetime], client: int) -> None:
        self._clock, self._client = clock, str(client)
        self._number: str | None = None
        self.rows = list[tuple[str, str, str]]()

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


def _firsts(root: Path, *events: str) -> dict[str, dict[str, datetime]]:
    """Each event's earliest moment per order, UTC, read once from the day's record; an order
    with none of an event is absent from it. No record raises."""
    firsts: dict[str, dict[str, datetime]] = {event: {} for event in events}
    with (root / TIMES).open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            if row["event"] in firsts:
                at = datetime.fromisoformat(row["at"])
                if at.utcoffset() is None:
                    raise ValueError(
                        f"order {row['order_id']}: {row['event']} at {row['at']} has no zone"
                    )
                at = at.astimezone(UTC)
                kept = firsts[row["event"]]
                kept[row["order_id"]] = min(at, kept.get(row["order_id"], at))
    return firsts


def first_fills(root: Path) -> dict[str, datetime]:
    """Each order's first fill moment, UTC, read back from the day's record under the desk's
    root; an order with no fill is absent, never given a moment. No record raises."""
    return _firsts(root, "fill")["fill"]


class Waits(NamedTuple):
    """Seconds from sent to first fill for each filled order, and the orders never filled."""

    seconds: dict[str, float]
    unfilled: tuple[str, ...]


def waits(root: Path) -> Waits:
    """How long each kept order waited from sent to its first fill; an order sent and never
    filled is named, never given a time. No record raises."""
    found = _firsts(root, "sent", "fill")
    sent, filled = found["sent"], found["fill"]
    return Waits(
        {o: (filled[o] - sent[o]).total_seconds() for o in sent if o in filled},
        tuple(o for o in sent if o not in filled),
    )


def told(root: Path) -> str:
    """The measured waits in one line against the wait an order is given; no record is said
    as none kept, never a zero."""
    if not (root / TIMES).exists():
        return "no order times kept"
    found = waits(root)
    seconds = sorted(found.seconds.values())
    middle = statistics.median(seconds) if seconds else 0.0
    line = (
        f"{len(seconds)} filled, middle {middle:g} s, longest {max(seconds, default=0.0):g} s "
        f"of {paper.FILL_SECONDS:g} s"
    )
    return line + (f"; never filled: {', '.join(found.unfilled)}" if found.unfilled else "")


def main(argv: list[str]) -> None:
    """`python -m desk.order_times ROOT`: say the measured waits."""
    sys.stdout.write(told(Path(argv[0])) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
