"""handpark - A LINE PARKED BY HAND (R-RUNNER-397): a symbol named in `parked.csv` under the
desk's data folder (symbol, who, why; one per row) is never bought by any rule while it is
listed. It is sold and stopped as ever. Delete its row and the next round buys it again.
THE ONE DOOR in: one row per symbol and parker (EMG-01). `park` adds a row unless that parker has
one (a row already there stands, as written), `held` reads a caller's own rows, and `release`
takes back the ones it names: a line two hands parked stays parked until each has released it.
The file is written whole, in place, by the desk's one writer of kept rows (desk/halt.py), and
read and written under that module's one lock.

WHAT IS NOT THE DESK'S OWN. A rehearsal's orders carry the rehearsal prefix, an id the desk
never makes for itself, so a fill under one is found on the account, never traded."""

from __future__ import annotations

import csv
from collections.abc import Collection
from pathlib import Path

from desk import halt

FILE = "parked.csv"
HEAD = ["symbol", "who", "why"]
REHEARSAL = "rehearsal-"  #: the front of every order id a rehearsal makes


def _rows(root: Path) -> list[list[str]]:
    """The file's rows, read under the one lock."""
    with halt._held(root):
        return _read(root)


def _read(root: Path) -> list[list[str]]:
    """The file's own rows under its head, as written. No file means none, a blank line is no
    row. A file with another head, or a row not of three fields, is an error naming it."""
    path = root / FILE
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8-sig") as kept:
        rows = [row for row in csv.reader(kept) if row]
    if rows[:1] != [HEAD]:
        raise ValueError(f"{path}: not a list of lines parked by hand (symbol, who, why)")
    for row in rows[1:]:
        if len(row) != len(HEAD):
            raise ValueError(f"{path}: row {row} is not three fields (symbol, who, why)")
    return rows[1:]


def parked(root: Path) -> dict[str, str]:
    """Each symbol parked by hand, with the words the buy's answer carries: each parker's who
    and why, in the file's order."""
    words: dict[str, list[str]] = {}
    for symbol, who, why in _rows(root):
        words.setdefault(symbol, []).append(f"{who}: {why}")
    return {symbol: "; ".join(each) for symbol, each in words.items()}


def park(root: Path, symbol: str, who: str, why: str) -> None:
    """Park a symbol unless `who` parked it already: every row already there is kept as written."""
    with halt._held(root, writing=True):
        rows = _read(root)
        if all(row[:2] != [symbol, who] for row in rows):
            halt._keep(root / FILE, tuple(HEAD), [*map(tuple, rows), (symbol, who, why)])


def held(root: Path, who: str) -> dict[str, str]:
    """The symbols `who` parked, each with its why as written."""
    return {symbol: why for symbol, by, why in _rows(root) if by == who}


def release(root: Path, who: str, symbols: Collection[str]) -> None:
    """Take back the rows `who` parked of the symbols named; every other row stands."""
    with halt._held(root, writing=True):
        rows = _read(root)
        kept = [row for row in rows if row[1] != who or row[0] not in symbols]
        if kept != rows:
            halt._keep(root / FILE, tuple(HEAD), map(tuple, kept))


def is_foreign(order_id: str) -> bool:
    """Whether a fill's order id is a rehearsal's, not the desk's own."""
    return order_id.startswith(REHEARSAL)
