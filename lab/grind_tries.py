"""grind_tries - HOW MANY TRIES THE SEARCH'S FOLDER HOLDS (RB-827), and a finished line's note.

A leaf: the ladder's side reads it with no part of the search. A line cut short is named."""

from __future__ import annotations

import json
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any, NamedTuple

from desk import bars
from lab import history_bars

FRAMES = tuple(n for n in history_bars.READS if n != bars.FIVE)  #: his frames beside the day


class Note(NamedTuple):
    """What a finished line's note keeps of one asking."""

    held: int  #: settings the file holds
    full: bool  #: every setting of the range tried
    sampled: bool  #: all it was asked tried, the range not
    tries: int  #: rows the file holds, each setting under each stop
    size: int  #: the file's size in bytes when the note was written
    found: bool  #: some setting under some stop earned above nothing after costs


def whole(file: Path, lines: Iterable[str]) -> Iterator[Any]:
    """What each line says; one cut short is named and passed over, a blank one passed over."""
    for number, text in enumerate(lines, 1):
        if not text.strip():
            continue
        try:
            yield json.loads(text)
        except ValueError as fault:  # told by name here: one torn line never stops the rest
            sys.stderr.write(f"passed over {file} line {number}, cut short: {fault}\n")


def notes_of(file: Path, older: bool = False) -> dict[str, Note]:
    """The line's notes still true of its file, each by its asking; none where either is missing.

    A note of five figures (written before finds were counted) is taken only `older`: it answers
    the count of tries, but cannot say whether there was a find, so a day never rests on it."""
    note = file.with_suffix(".note")
    if not (file.is_file() and note.is_file()):
        return {}
    size = file.stat().st_size
    with note.open(encoding="utf-8") as kept:
        read: Any = next(whole(note, kept), {})
    return {
        k: n
        for k, v in (read.items() if isinstance(read, dict) else ())
        if isinstance(v, list) and (len(v) == 6 or (older and len(v) == 5))
        if (n := Note(*v, *([False] * (6 - len(v))))).size == size
    }


def tries(folder: Path) -> int:
    """RB-827: every try the folder's files hold, each setting under each stop, on every line of
    every family, counted once; the number the ladder's luck rung reads."""
    total = 0
    for file in folder.glob("*.jsonl"):
        if notes := notes_of(file, older=True):
            total += next(iter(notes.values())).tries
            continue
        with file.open(encoding="utf-8") as kept:
            next(kept, None)
            total += sum(len(rows) for rows in whole(file, kept) if isinstance(rows, list))
    return total
