"""keeper_receipt - THE KEEPER'S DATED RECEIPT: a file a day in `receipts`, a line for each call
that did anything: what was done, what was missed and which newest bars ARRIVED (DQ-10, DQ-12).

A bar arrived at the first call that found it as a line's newest bar of a span, and the receipt
says its span, moment and source (as the store holds them) beside the call's time. What the call
saw (`held`) is carried in its own receipt line, so one append says both: a keeper killed in the
middle of the line leaves a torn line, skipped, and says the arrivals again at its restart, never
not at all. A torn line is ended before the next is written. Nothing is replaced, renamed or
rewritten: Windows refuses that to a file a reader holds open (pattern 19, 23 Nov)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from desk import bars
from desk.lines import Line

RECEIPTS = "receipts"
TAIL = 32768  #: bytes read back from a day file: a dozen lines of 22 lines x 2 spans


def _tail(path: Path) -> bytes:
    """The last `TAIL` bytes of a file that grows all day: whole lines, bar the first."""
    with path.open("rb") as held:
        held.seek(max(0, path.stat().st_size - TAIL))
        return held.read()


def _seen(folder: Path) -> dict[str, str]:
    """The newest bars the last whole receipt line saw, by line and span; none before the first."""
    for day in sorted(folder.glob("*.jsonl"), reverse=True):
        for row in reversed(_tail(day).decode("utf-8").splitlines()):
            try:
                held: dict[str, str] | None = json.loads(row).get("held")
            except json.JSONDecodeError:  # a line torn by a kill: the one before it is the last
                continue
            if held is not None:  # a line of the earlier form carries none
                return held
    return {}


def newest(hot: Path, lines: Sequence[Line]) -> dict[str, str]:
    """Each line's newest bar of each span: its moment and source, by "VENUE:SYMBOL span"."""
    found = {}
    for line in lines:
        for span in (bars.DAILY, bars.FIVE):
            try:
                got = bars.newest(hot, line, span)
            except (LookupError, FileNotFoundError):  # never held, or no round has landed
                continue
            if got:
                found[f"{line.venue}:{line.symbol} {span}"] = f"{got[0]} {got[1].value}"
    return found


def write(
    home: Path, now: datetime, done: list[str], missed: list[str], held: dict[str, str]
) -> dict[str, str]:
    """The call's receipt line, with the bars of `held` that are new since the last call; given
    back: those arrivals."""
    (folder := home / RECEIPTS).mkdir(exist_ok=True)
    seen = _seen(folder)
    arrived = {name: said for name, said in held.items() if seen.get(name) != said}
    fields = {"at": now.isoformat(), "done": done, "missed": missed, "arrived": arrived}
    line = json.dumps({**fields, "held": held})
    path = folder / f"{now.date()}.jsonl"
    torn = path.is_file() and not path.read_bytes().endswith(b"\n")
    with path.open("a", encoding="utf-8", newline="\n") as out:
        out.write(("\n" if torn else "") + line + "\n")
    return arrived
