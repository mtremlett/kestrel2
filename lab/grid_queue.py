"""grid_queue - THE LADDER'S WAITING_FILE LIST OF THE SEARCH'S FINDS, KEPT IN A FILE (RB-828).

A find, and only a find, is put on the list with its family, setting, line, bar size, stop and the
count of tries it was picked from. The same find put on twice is kept once; a lead or a refusal is
refused by name, and a find with no tries is refused, since its luck could not be judged. The file
holds one line a find, in the order put on, and reading it back gives exactly what was put on.

`judge_kept` is the one caller from the per-ticker grind: each line's kept file is judged by
`lab/grid_judge.py`, and each find goes on the list with the count of every row the file holds.
A line's file of another frame (`-1h`, `-4h`, `-1wk`) is judged alike on that frame's sealed
bars, named for the frame; a find on bars under an hour is a lead only, never listed.
`python -m lab.grid_queue` judges the data folder's grind on sealed prices; a file it cannot judge
is named with its reason, the rest still judged, and the command ends red.
A file judged is noted beside the list with its size and time, its prices, its
neighbourhood, a leg's cost and the version of every module the verdict reaches (`cell.RUNGS`), and
is not opened again while all stand and the list holds its finds.
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from desk.lines import Line
from desk.spans import DAILY, Timed
from desk.store import Bar
from lab import grid_judge, grid_search, history_bars, search_waves, universe
from lab.cell import RUNGS
from lab.grid_finds import Found, Kind
from lab.grid_search import Priced
from lab.history_bars import SEALED_TO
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
    with path.open("a", encoding="utf-8") as kept:
        kept.write(json.dumps(_row_of(entry)) + "\n")


def waiting(path: Path) -> tuple[Entry, ...]:
    """The list read back from its file, in order; no file is an empty list."""
    if not path.exists():
        return ()
    with path.open(encoding="utf-8") as kept:
        rows = [json.loads(r) for r in kept]
    return tuple(map(_entry, rows))


def _row_of(entry: Entry) -> list[object]:
    """A find as written: a decimal value quoted."""
    values = [v if isinstance(v, int) else str(v) for v in entry.setting]
    return [entry.family, values, entry.line, entry.timeframe, entry.stop, entry.tries]


def _entry(row: list[Any]) -> Entry:
    """A written find read back whole."""
    family, values, line, timeframe, stop, tries = row
    return Entry(family, _value_back(values), line, timeframe, stop, tries)


def _value_back(values: list[Value | str]) -> Setting:
    """A written setting's values: whole numbers stay whole, a quoted one is a decimal."""
    return tuple(Decimal(v) if isinstance(v, str) else v for v in values)


def _noted(record: Path) -> dict[str, tuple[str, list[list[object]]]]:
    """Each file judged before, with what it was judged on and its finds; a later note wins. A
    line cut short by a stopped run notes nothing, so its file is judged again."""
    if not record.exists():
        return {}
    notes = {}
    with record.open(encoding="utf-8") as kept:
        for line in kept:
            with suppress(json.JSONDecodeError):  # a torn note is no note: judged again
                name, stamp, finds = json.loads(line)
                notes[name] = (stamp, finds)
    return notes


def _judge_file(
    file: Path, line: Line, bars: Sequence[Priced], path: Path, timeframe: str
) -> list[Entry]:
    """Judge one line's kept file, put each find on the list once and give the finds back."""
    family = file.stem.split("-")[0]
    tries, found = grid_judge.judge(file, line, bars, timeframe)
    where = f"{line.venue}-{line.symbol}"
    finds: list[Entry] = []
    for stop, find in found:
        if find.kind is Kind.FIND and find.setting is not None:
            finds.append(Entry(family, find.setting, where, timeframe, stop, tries))
            add(
                path,
                find,
                family=family,
                line=where,
                timeframe=timeframe,
                stop=stop,
                tries=tries,
            )
    return finds


def _judge_new(
    file: Path,
    line: Line,
    bars: Sequence[Priced],
    path: Path,
    timeframe: str,
    judged_on: str,
    note: tuple[str, list[list[object]]] | None,
    listed: set[Entry],
) -> None:
    """Judge a file unless it, what it is judged on and its finds on the list all stand as noted;
    a file judged is noted, a refused one never."""
    size, changed = file.stat().st_size, file.stat().st_mtime_ns
    wave = search_waves.WAVES.get(file.stem.split("-")[0])
    stamp = f"{size} {changed} {judged_on} {wave}"
    if note and note[0] == stamp and {_entry(row) for row in note[1]} <= listed:
        return
    finds = _judge_file(file, line, bars, path, timeframe)
    done = [file.name, stamp, [_row_of(f) for f in finds]]
    with _record(path).open("a", encoding="utf-8") as notes:
        notes.write(f"\n{json.dumps(done)}\n")  # its own line, past a torn one


def _record(path: Path) -> Path:
    """The notes of the files judged, beside the list."""
    return path.with_name(f"{path.stem}_judged.jsonl")


def judge_kept(
    folder: Path,
    bars_of: Callable[[Line], Sequence[Bar]],
    path: Path,
    frames: Mapping[str, Callable[[Line], Sequence[Timed]]] | None = None,
) -> dict[str, str]:
    """Judge every daily file and other frame's file the grind kept in the folder, and put each
    find on the list; a file that cannot be judged (one of a frame with no bars given too) is
    refused by name with its reason, and the files after it are judged."""
    lines = {(each.venue, each.symbol): each for each in universe.UNIVERSE}
    refused: dict[str, str] = {}
    noted, listed = _noted(_record(path)), set(waiting(path))
    code = f"{RUNGS['lab.grid_queue']} {grid_search.LEG}"  #: every file the verdict reaches
    prices: dict[tuple[Line, str], str] = {}
    for file in sorted(folder.glob("*.jsonl")):
        family, *where = file.stem.split("-")
        if len(where) not in (2, 3):
            continue
        span = where[2] if len(where) == 3 else DAILY
        try:
            if (venue_symbol := (where[0], where[1])) not in lines:
                raise ValueError(f"{file}: {venue_symbol} is no line of the universe")
            line = lines[venue_symbol]
            read = bars_of if len(where) == 2 else (frames or {}).get(span)
            if read is None:
                raise ValueError(f"{file}: no {span} bars were given to judge it on")
            bars = read(line)
            if (line, span) not in prices:
                prices[line, span] = grid_judge.key_of("", bars)
            judged_on = f"{prices[line, span]} {code}"
            _judge_new(file, line, bars, path, span, judged_on, noted.get(file.name), listed)
        except ValueError as fault:  # told by name below and in main's red end, never dropped
            refused[file.name] = str(fault)
    return refused


def _sealed(read: Callable[[Line], Sequence[object]]) -> Callable[[Line], list[Timed]]:
    """A frame's reader held to the sealed year, its bars cut as the grind cut them."""

    def sealed(line: Line) -> list[Timed]:
        return [b for b in read(line) if isinstance(b, Timed) and b.start.date() <= SEALED_TO]

    return sealed


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.grid_queue`: judge the grind's folder in the data folder on the lines'
    sealed prices of each file's frame, say each file refused and the finds the list holds;
    red if any refused."""
    if argv:
        raise ValueError(f"{list(argv)}: the command takes no arguments")
    home = Path(env["KESTREL2_DATA"])
    path = home / WAITING_FILE
    others = (span for span in history_bars.READS if span != DAILY)
    frames = {span: _sealed(history_bars.reader(home, span)) for span in others}
    refused = judge_kept(home / "grind", history_bars.reader(home, sealed=True), path, frames)
    for name, reason in refused.items():
        sys.stdout.write(f"refused {name}: {reason}\n")
    sys.stdout.write(f"the ladder's waiting list holds {len(waiting(path))} find(s)\n")
    return 1 if refused else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
