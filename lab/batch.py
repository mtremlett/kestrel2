"""batch - THE LADDER'S BATCH SERVICE: many cells run in turn, each outcome kept as it
finishes, so a bad cell is recorded and the rest carry on, and a restart takes up where the
last run stopped. A result is kept by its key, the code and every bar it read, so a cell is
run again only when one of them has changed.

The journal holds one JSON line per finished cell, appended and forced to disk before the
next cell starts, its line named by symbol and venue, since one symbol can be two companies.
A line a stop cut short is a cell that never finished: it is cut off and
the cell run again. A cell's bars are read on every run, to find its key; only a record
under that key counts as done, so one under other code or other bars does not. A failed
cell is run again, as what failed it may lie outside that code or in data since mended. An
outcome is written only where it differs from the cell's last line, so the last line of a
cell is always its outcome now: a cell that fails the same way every pass of a week does not
grow its journal, and one whose record is found again after a failure has it written again.
A run is refused when the
code on disk is no longer the code the process loaded, since its records would claim code it
is not running: each batch runs in a fresh process, and one process at a time works on a
journal.
"""

from __future__ import annotations

import json
import os
import traceback
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, TypeVar

from desk.lines import Line
from desk.spans import DAILY
from desk.store import Bar
from lab import cell, universe
from lab.cell import Cell, Key, Record, Trade


@dataclass(frozen=True)
class Failed:
    cell: Cell
    code: str  #: the code version that failed on it
    error: str  #: the exception's type, message and the line that raised it


Outcome = Record | Failed
Bars = Callable[[Line], Sequence[Bar]]  #: a line's bars, oldest first
#: the journal's kept rows the loaded code can reuse, by cell, code and data
Kept = dict[tuple[str, ...], dict[str, Any]]
T = TypeVar("T")


def attempt(call: Callable[[], T]) -> T | Exception:
    """What `call` gives back, or what it raised, handed to the caller to record."""
    try:
        return call()
    except Exception as error:  # noqa: BLE001 - handed back and recorded; the rest run
        return error


def stored(path: Path) -> Bars:
    """Each line's bars as research reads them (`universe.read`) from the history database
    beside the live file at path: the longest unscaled run."""
    return lambda line: universe.read(path, line).bars


def run(cells: Sequence[Cell], bars: Bars, journal: Path) -> tuple[Outcome, ...]:
    """Every cell's outcome, in order; a record the journal holds under its key is not rerun."""
    if cell.code_version() != cell.LOADED:
        raise RuntimeError(
            "the code on disk has changed since this process loaded it: "
            f"loaded {cell.LOADED}, on disk {cell.code_version()}, journal {journal}"
        )
    kept, last, whole = _resume(journal)
    outcomes: list[Outcome] = []
    with journal.open("ab") as out:
        out.truncate(whole)
        for todo in cells:
            outcome = _one(todo, bars, kept)
            new = _dump(outcome)
            if last.get(tuple(row(todo))) != new:
                out.write(json.dumps(new).encode() + b"\n")
                out.flush()
                os.fsync(out.fileno())
                last[tuple(row(todo))] = new
            if isinstance(outcome, Record):
                kept[_id(outcome.key)] = new
            outcomes.append(outcome)
    return tuple(outcomes)


def _one(todo: Cell, bars: Bars, kept: Kept) -> Outcome:
    def judged() -> Record:
        line = bars(todo.line)
        key = cell.key(todo, line)
        found = kept.get(_id(key))
        return cell.run(todo, line) if found is None else record(todo, found)

    got = attempt(judged)
    if not isinstance(got, Exception):
        return got
    at = traceback.extract_tb(got.__traceback__)[-1]
    where = f"{Path(at.filename).name}:{at.lineno} in {at.name}"  # the cause, found in the journal
    return Failed(todo, cell.LOADED, f"{type(got).__name__}: {got} [{where}]")


def _lines(journal: Path) -> Iterator[tuple[dict[str, Any], int]]:
    """Each whole line of the journal as its row and the journal's length up to its end, read a
    line at a time; a line a stop cut short is not given. A garbled line is refused by journal
    and number."""
    if not journal.exists():
        return
    end = 0
    with journal.open("rb") as lines:
        for number, line in enumerate(lines, start=1):
            if not line.endswith(b"\n"):
                return
            end += len(line)
            try:
                yield json.loads(line), end
            except ValueError as error:
                raise ValueError(
                    f"journal {journal} line {number} cannot be read: {error}"
                ) from error


def stream(journal: Path) -> Iterator[dict[str, Any]]:
    """Every outcome the journal holds, oldest first, one at a time."""
    return (found for found, _ in _lines(journal))


def count(journal: Path) -> int:
    """How many outcomes the journal holds."""
    return sum(1 for _ in _lines(journal))


def rows(journal: Path) -> list[dict[str, Any]]:
    """Every outcome the journal holds, oldest first: a record, or a failure and its error."""
    return list(stream(journal))


def _resume(journal: Path) -> tuple[Kept, dict[tuple[str, ...], dict[str, Any]], int]:
    """The journal's records the loaded code can reuse by key (one under other code never
    matches, so it is never built), each cell's last outcome there, and the journal's length
    up to a line a stop cut short."""
    found: Kept = {}
    last: dict[tuple[str, ...], dict[str, Any]] = {}
    whole = 0
    for r, end in _lines(journal):
        whole = end
        last[tuple(r["cell"])] = r
        if r["code"] == cell.LOADED and "error" not in r:
            found[(*r["cell"], r["code"], r["data"])] = r
    return found, last, whole


def _id(key: Key) -> tuple[str, ...]:
    return (*row(key.cell), key.code, key.data)


def _dump(outcome: Outcome) -> dict[str, Any]:
    if isinstance(outcome, Failed):
        return {"cell": row(outcome.cell), "code": outcome.code, "error": outcome.error}
    key, trades = outcome.key, [[_day(t.bought), _day(t.sold)] for t in outcome.trades]
    return {
        "cell": row(key.cell),
        "code": key.code,
        "data": key.data,
        "bars": outcome.bars,
        "trades": trades,
    }


def record(todo: Cell, kept: dict[str, Any]) -> Record:
    """The record a cell's kept journal row (`rows`) holds, its key's code and data included."""
    return Record(Key(todo, kept["code"], kept["data"]), *_load(kept))


def _load(row: dict[str, Any]) -> tuple[int, tuple[Trade, ...]]:
    return int(row["bars"]), tuple(Trade(_date(b), s and _date(s)) for b, s in row["trades"])


def row(todo: Cell) -> list[str]:
    """A cell as the journal names it: its strategy, its line by symbol and venue, its window,
    and its span when not daily (so every daily row keeps its name, an hourly one is its own)."""
    line, window = todo.line, [todo.start.isoformat(), todo.end.isoformat()]
    named = [todo.strategy, line.symbol, line.venue, *window]
    return named if todo.span == DAILY else [*named, todo.span]


def _day(day: date | None) -> str | None:
    return None if day is None else day.isoformat()


_date = date.fromisoformat
