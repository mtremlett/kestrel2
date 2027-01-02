"""sweep - WHERE THE GRID'S CELLS ARE KEPT, AND THE LOCK ON THEM: a ticker's bars from the history
database, its own journal in its venue's folder (one symbol can be two companies), and one pass at
a time on a folder of journals, by a lock the system lets go if the pass dies.

The pass that swept every strategy over every ticker is gone with the old search it fed; the
searches are `lab/grind.py`, `lab/grid_search.py` and `lab/pooled_run.py`.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import IO

from desk import venues
from desk.lines import NO_TAX, STAMP_DUTY, Line
from desk.store import Bar
from lab import universe

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl

LOCK = "pass.lock"
HOLDER = "pass.holder"  #: beside the lock: the holding pass's process id and UTC start


def held(root: Path) -> tuple[Line, ...]:
    """Every ticker the research store at root holds bars for, venue by venue, in order. One
    on the research list is its own line; any other is plain (no leverage), quoted in its
    venue's currency, and a London share pays stamp duty, as the list's shares do."""
    known = {(line.symbol, line.venue): line for line in universe.UNIVERSE}
    money = {"LSE": ("GBP", STAMP_DUTY), "US": ("USD", NO_TAX)}
    return tuple(
        known.get((path.stem, venue), Line(path.stem, venue, *money[venue][:1], 1, money[venue][1]))
        for venue in sorted(venues.RULES)
        for path in sorted((root / venue).glob("*.csv"))
        if not path.stem.endswith(".faults")  # a note beside the bars, never a ticker
    )


def journal(kept: Path, line: Line) -> Path:
    """Where a ticker's cells are kept: its venue's folder, as its bars are."""
    return kept / line.venue / f"{line.symbol}.jsonl"


def reader(path: Path) -> Callable[[Line], tuple[Bar, ...]]:
    """A ticker's bars from the history database beside the live file at path, one ticker's
    at a time (a read that fails is tried, and fails, for each cell)."""

    @lru_cache(maxsize=1)
    def bars(line: Line) -> tuple[Bar, ...]:
        return universe.read(path, line).bars

    return bars


def alone(kept: Path) -> IO[bytes]:
    """The folder of journals held for one pass, by a lock the system lets go if it dies."""
    kept.mkdir(parents=True, exist_ok=True)
    lock = (kept / LOCK).open("ab")
    try:
        if sys.platform == "win32":
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as held:
        lock.close()
        note = kept / HOLDER
        who = note.read_text("utf-8").strip() if note.exists() else ""  # bounded: one short line
        raise RuntimeError(
            f"another pass is at work on {kept}: held by {who or 'holder unknown'}"
        ) from held
    (kept / HOLDER).write_text(f"pid {os.getpid()} since {datetime.now(UTC).isoformat()}", "utf-8")
    return lock
