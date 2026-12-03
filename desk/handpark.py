"""handpark - A LINE PARKED BY HAND (R-RUNNER-397): a symbol named in `parked.csv` under the
desk's data folder (symbol, who, why; one per row) is never bought by any rule while it is
listed. It is sold and stopped as ever. Delete its row and the next round buys it again.
THE ONE DOOR in: `park` adds a row (his own row stands first), `release` takes back the rows
a caller made on an earlier day, its why beginning with that day's date (EMG-01).

WHAT IS NOT THE DESK'S OWN. A rehearsal's orders carry the rehearsal prefix, an id the desk
never makes for itself, so a fill under one is found on the account, never traded."""

from __future__ import annotations

import csv
from pathlib import Path

FILE = "parked.csv"
HEAD = ["symbol", "who", "why"]
REHEARSAL = "rehearsal-"  #: the front of every order id a rehearsal makes


def _rows(root: Path) -> list[list[str]]:
    """The file's own rows under its head, as written. No file means none. A file with another
    head is an error, never an empty list."""
    path = root / FILE
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as kept:
        rows = list(csv.reader(kept))
    if rows[:1] != [HEAD]:
        raise ValueError(f"{path}: not a list of lines parked by hand (symbol, who, why)")
    return rows[1:]


def parked(root: Path) -> dict[str, str]:
    """Each symbol parked by hand, with the words the buy's answer carries: who parked it, why."""
    return {symbol: f"{who}: {why}" for symbol, who, why in _rows(root)}


def _write(root: Path, rows: list[list[str]]) -> None:
    """The whole list, head first."""
    with (root / FILE).open("w", newline="", encoding="utf-8") as kept:
        csv.writer(kept).writerows([HEAD, *rows])


def park(root: Path, symbol: str, who: str, why: str) -> None:
    """Park a symbol unless it is parked already: every row already there is kept as written."""
    rows = _rows(root)
    if all(row[0] != symbol for row in rows):
        root.mkdir(parents=True, exist_ok=True)
        _write(root, [*rows, [symbol, who, why]])


def release(root: Path, who: str, today: str) -> None:
    """Take back the rows `who` parked on an earlier day: why not beginning with today."""
    rows = _rows(root)
    kept = [row for row in rows if row[1] != who or row[2].startswith(today)]
    if kept != rows:
        _write(root, kept)


def is_foreign(order_id: str) -> bool:
    """Whether a fill's order id is a rehearsal's, not the desk's own."""
    return order_id.startswith(REHEARSAL)
