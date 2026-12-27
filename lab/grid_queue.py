"""grid_queue - THE LADDER'S WAITING_FILE LIST OF THE SEARCH'S FINDS, KEPT IN A FILE (RB-828).

A find, and only a find, is put on the list with its family, setting, line, bar size, stop and the
count of tries it was picked from. The same find put on twice is kept once; a lead or a refusal is
refused by name, and a find with no tries is refused, since its luck could not be judged. The file
holds one line a find, in the order put on, and reading it back gives exactly what was put on.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from lab.grid_finds import Found, Kind
from lab.plateau import Setting, Value

#: The waiting list's file name in the data folder.
WAITING_FILE = "ladder_waiting.jsonl"


@dataclass(frozen=True)
class Entry:
    """One find waiting for the ladder, with the tries it was picked from."""

    family: str
    setting: Setting
    line: str
    timeframe: str
    stop: str
    tries: int


def add(
    path: Path,
    found: Found,
    *,
    family: str,
    line: str,
    timeframe: str,
    stop: str,
    tries: int,
) -> None:
    """Put a find on the list once; a lead, a refusal or a find with no tries is refused."""
    if found.kind is not Kind.FIND or found.setting is None:
        raise ValueError(f"{family} {line}: a {found.kind.value} is not put on: {found.reason}")
    if tries < 1:
        raise ValueError(f"{family} {line}: tries {tries} - a find's luck cannot be judged")
    entry = Entry(family, found.setting, line, timeframe, stop, tries)
    if entry in waiting(path):
        return
    values = [v if isinstance(v, int) else str(v) for v in found.setting]
    row: list[object] = [family, values, line, timeframe, stop, tries]
    with path.open("a", encoding="utf-8") as kept:
        kept.write(json.dumps(row) + "\n")


def waiting(path: Path) -> tuple[Entry, ...]:
    """The list read back from its file, in order; no file is an empty list."""
    if not path.exists():
        return ()
    with path.open(encoding="utf-8") as kept:
        rows = [json.loads(r) for r in kept]
    return tuple(Entry(f, _value_back(s), ln, tf, st, n) for f, s, ln, tf, st, n in rows)


def _value_back(values: list[Value | str]) -> Setting:
    """A written setting's values: whole numbers stay whole, a quoted one is a decimal."""
    return tuple(Decimal(v) if isinstance(v, str) else v for v in values)
