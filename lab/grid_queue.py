"""grid_queue - THE LADDER'S WAITING_FILE LIST OF THE SEARCH'S FINDS, KEPT IN A FILE (RB-828).

A find, and only a find, is put on the list with its family, setting, line, bar size, stop and the
count of tries it was picked from. The same find is kept once, its count
rising to the search's `tries` as more is searched, or beside itself where a caller's own count is
above both, until the search passes it; a lead or a refusal is
refused by name, and a find with no tries is refused, since its luck could not be judged. The file
only gains lines: a find put on, or its risen count, which takes the place of those before it.

`judge_kept` is the one caller from the per-ticker grind: each line's kept file is judged by
`lab/grid_judge.py`, and each find goes on the list with the count of every row of every
kept file.
A line's file of another frame (`-1h`, `-4h`, `-1wk`) is judged alike on that frame's sealed
bars, named for the frame; a find on bars under an hour is a lead only, never listed.
`python -m lab.grid_queue` judges the data folder's grind on sealed prices; a file it cannot judge
is named with its reason, the rest still judged, and the command ends red.
A file judged is noted beside the list with its size and time, its prices, its
neighbourhood, a leg's cost and the version of every module the verdict reaches (`cell.RUNGS`), and
is not opened again while all stand and the list holds its finds.
After `JUDGE_STRETCH` a call opens no further file, ends well and says how many are left: files
never judged or changed since go first, and each call starts past the file the last reached.
A line's prices are read once a call.
A file headed for other prices of its line is passed over and said, never refused: it stays as it
is, its tries counted, until the grind sets it by and searches the line again (`grind`).
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, replace
from decimal import Decimal
from functools import cache, partial
from pathlib import Path
from typing import Any, NamedTuple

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
FIND_HEAD = "find-"  #: how the name of every find begins, and of nothing else on the board
ASIDE = "stale"  #: the folder inside the grind's for files of prices since changed
JUDGE_STRETCH = 300.0  #: seconds after which a call opens no further kept file


@dataclass(frozen=True)
class Entry:
    """One find waiting for the ladder, with the tries it was picked from."""

    family: str
    setting: Setting
    line: str
    timeframe: str
    stop: str
    tries: int

    @property
    def name(self) -> str:
        """The one name the ladder's board is asked it by."""
        setting = ".".join(map(str, self.setting))
        parts = (self.family, setting, self.line, self.timeframe, self.stop, self.tries)
        return FIND_HEAD + "-".join(map(str, parts))


@cache
def walked() -> dict[str, Line]:
    """Every line the search walks, his own and then the research list's, by venue and symbol."""
    return {f"{ln.venue}-{ln.symbol}": ln for ln in (*universe.UNIVERSE, *universe.WATCHLIST)}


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
    _put(path, (entry,), _searched(path.parent / "grind"))


def _put(path: Path, new: Sequence[Entry], least: int = 0) -> None:
    """Raise every find held under `least` tries to it, then put on each of `new`, at no fewer
    than `least`, unless it is held with as many tries."""
    held = _held(path)
    rows: list[list[object]] = []
    for name, counts in held.items():
        if min(counts) < least:
            counts[:] = [max(least, *counts)]
            rows.append([*_row_of(replace(name, tries=counts[0])), True])  # risen
    for entry in new:
        counts = held.setdefault(replace(entry, tries=0), [])
        count = max(entry.tries, least)
        if all(had < count for had in counts):
            counts.append(count)
            rows.append(_row_of(replace(entry, tries=count)))
    if rows:
        with path.open("a", encoding="utf-8") as kept:
            kept.writelines(json.dumps(row) + "\n" for row in rows)


def _held(path: Path) -> dict[Entry, list[int]]:
    """Each find in the file, its tries left at nought, with the counts it stands under: a risen
    line takes the place of the find's lines before it."""
    held: dict[Entry, list[int]] = {}
    if path.exists():
        with path.open(encoding="utf-8") as kept:
            for row in map(json.loads, kept):
                entry = _entry(row[:6])
                counts = held.setdefault(replace(entry, tries=0), [])
                if row[6:]:  # a risen line ends in true
                    counts.clear()
                counts.append(entry.tries)
    return held


def waiting(path: Path) -> tuple[Entry, ...]:
    """The list read back from its file, in the order first put on; no file is an empty list."""
    return tuple(replace(e, tries=n) for e, counts in _held(path).items() for n in counts)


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


class Note(NamedTuple):
    """What a finished line's note keeps of one asking."""

    held: int  #: settings the file holds
    full: bool  #: every setting of the range tried
    sampled: bool  #: all it was asked tried, the range not
    tries: int  #: rows the file holds, each setting under each stop
    size: int  #: the file's size in bytes when the note was written
    found: bool  #: some setting under some stop earned above nothing after costs


def tries(folder: Path) -> int:
    """RB-827: every try the folder's files hold, each setting under each stop, on every line of
    every family, counted once; the number the ladder's luck rung reads."""
    total = 0
    for file in (*folder.glob("*.jsonl"), *folder.glob(f"{ASIDE}/*.jsonl")):
        if notes := notes_of(file, older=True):
            total += next(iter(notes.values())).tries
            continue
        kept = grid_search.whole_lines(file)
        next(kept, None)
        total += sum(len(json.loads(text)) for text in kept)
    return total


def notes_of(file: Path, older: bool = False) -> dict[str, Note]:
    """The line's notes still true of its file, each by its asking; none where either is missing.

    A note of five figures (written before finds were counted) is taken only `older`: it answers
    the count of tries, but cannot say whether there was a find, so a day never rests on it."""
    note = file.with_suffix(".note")
    if not (file.is_file() and note.is_file()):
        return {}
    size = file.stat().st_size
    read = json.loads(note.read_text(encoding="utf-8"))  # bounded: askings at one size
    return {
        k: n
        for k, v in read.items()
        if len(v) == 6 or (older and len(v) == 5)
        if (n := Note(*v, *([False] * (6 - len(v))))).size == size
    }


_searched = tries  #: the count, for `add`, whose own argument is `tries`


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
    file: Path,
    line: Line,
    bars: Sequence[Priced],
    path: Path,
    timeframe: str,
    total: Callable[[], int],
) -> list[Entry]:
    """Judge one line's kept file, put each find on the list once and give the finds back."""
    family = file.stem.split("-")[0]
    _, found = grid_judge.judge(file, line, bars, timeframe)
    where = f"{line.venue}-{line.symbol}"
    finds: list[Entry] = []
    for stop, find in found:
        if find.kind is Kind.FIND and find.setting is not None:
            finds.append(Entry(family, find.setting, where, timeframe, stop, total()))
    if finds:
        _put(path, finds, total())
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
    total: Callable[[], int],
) -> None:
    """Judge a file unless it, what it is judged on and its finds on the list all stand as noted;
    a file judged is noted, one refused or passed over as for earlier prices never."""
    stamp = _stamp(file, judged_on)
    if note and note[0] == stamp and _all_listed(note, listed):
        return
    if bars and _for_earlier_prices(file, judged_on.split()[0]):  # no bars: cannot be told
        sys.stdout.write(f"passed over {file.name}: written for earlier prices\n")
        return
    finds = _judge_file(file, line, bars, path, timeframe, total)
    done = [file.name, stamp, [_row_of(f) for f in finds]]
    with _record(path).open("a", encoding="utf-8") as notes:
        notes.write(f"\n{json.dumps(done)}\n")  # its own line, past a torn one


def _for_earlier_prices(file: Path, digest: str) -> bool:
    """Whether the file is headed as the grind heads one of its family, but for other prices than
    those of `digest`. A head of any other shape is not told apart from damage, so it is judged."""
    if (head := next(grid_search.whole_lines(file), None)) is None:
        return False
    family, key = file.stem.split("-")[0], str(json.loads(head))
    return key != f"{family} {digest}" and bool(re.fullmatch(f"{family} [0-9a-f]{{64}}", key))


def _stamp(file: Path, judged_on: str) -> str:
    """What a file's note holds it was judged on: its size and time, `judged_on` and its wave."""
    held = file.stat()
    wave = search_waves.WAVES.get(file.stem.split("-")[0])
    return f"{held.st_size} {held.st_mtime_ns} {judged_on} {wave}"


def _all_listed(note: tuple[str, list[list[object]]], listed: set[Entry]) -> bool:
    """Whether every find the note holds is still on the list."""
    return {replace(_entry(r), tries=0) for r in note[1]} <= listed


def _in_turn(
    folder: Path,
    noted: Mapping[str, tuple[str, list[list[object]]]],
    listed: set[Entry],
    code: str,
    reached: Path,
) -> list[tuple[bool, Path, list[str]]]:
    """The kept files in the order a call takes them, each with whether it is fresh (never judged,
    or changed since, as far as is told without its prices): fresh ones first, then in the waves'
    order from past the file the last call reached, so a refused one holds none back for ever."""
    last = ""
    with suppress(FileNotFoundError, json.JSONDecodeError):  # no mark: from the start
        last = json.loads(reached.read_text(encoding="utf-8"))  # bounded: one name
    kept: list[tuple[bool, Path, list[str]]] = []
    for file, where in search_waves.kept_files(folder):
        note = noted.get(file.name)
        fresh = True
        if note and _all_listed(note, listed):
            before, after = _stamp(file, "\n").split("\n")  # all but the prices' key
            fresh = not (note[0].startswith(before) and note[0].endswith(f" {code}{after}"))
        kept.append((fresh, file, where))
    at = next((i + 1 for i, (_, file, _) in enumerate(kept) if file.name == last), 0)
    return sorted(kept[at:] + kept[:at], key=lambda each: not each[0])


def _record(path: Path) -> Path:
    """The notes of the files judged, beside the list."""
    return path.with_name(f"{path.stem}_judged.jsonl")


def _say_left(left: Sequence[tuple[bool, Path, list[str]]]) -> None:
    """Say how many files a call's stretch left unopened; nothing when none."""
    if left:
        fresh = sum(new for new, _, _ in left)
        sys.stdout.write(
            f"{fresh} kept files left to judge, {len(left) - fresh} judged before not yet "
            "checked against their prices: the next call carries on\n"
        )


def judge_kept(
    folder: Path,
    bars_of: Callable[[Line], Sequence[Bar]],
    path: Path,
    frames: Mapping[str, Callable[[Line], Sequence[Timed]]] | None = None,
) -> dict[str, str]:
    """Judge the daily files and other frames' files the grind kept in the folder, until
    `JUDGE_STRETCH` is spent, and put each find on the list; say how many are left. A file that
    cannot be judged (one of a frame with no bars given too) is refused by name with its reason,
    and the files after it are judged."""
    ends = time.monotonic() + JUDGE_STRETCH
    lines = {(ln.venue, ln.symbol): ln for ln in (*universe.UNIVERSE, *universe.WATCHLIST)}
    refused: dict[str, str] = {}
    noted, total = _noted(_record(path)), cache(partial(tries, folder))  # counted if needed
    listed = {replace(e, tries=0) for e in waiting(path)}
    code = f"{RUNGS['lab.grid_queue']} {grid_search.LEG}"  #: every file the verdict reaches
    reached = path.with_name(f"{path.stem}_reached.json")
    turn = _in_turn(folder, noted, listed, code, reached)
    #: each line's prices and their key, read once a call; the stretch bounds how many
    held: dict[tuple[Line, str], tuple[Sequence[Bar | Timed], str]] = {}
    opened = 0
    for _, file, where in turn:
        if opened and time.monotonic() >= ends:
            break
        opened += 1
        span = where[2] if len(where) == 3 else DAILY
        try:
            if (venue_symbol := (where[0], where[1])) not in lines:
                raise ValueError(f"{file}: {venue_symbol} is no researched or held line")
            line = lines[venue_symbol]
            read = bars_of if len(where) == 2 else (frames or {}).get(span)
            if read is None:
                raise ValueError(f"{file}: no {span} bars were given to judge it on")
            if (line, span) not in held:
                bars: Sequence[Bar | Timed] = read(line)
                held[line, span] = bars, grid_judge.key_of("", bars)
            bars, prices = held[line, span]
            judged_on = f"{prices} {code}"
            _judge_new(file, line, bars, path, span, judged_on, noted.get(file.name), listed, total)
        except ValueError as fault:  # told by name below and in main's red end, never dropped
            refused[file.name] = str(fault)
        reached.write_text(json.dumps(file.name), encoding="utf-8")
    _say_left(turn[opened:])
    if waiting(path):  # finds listed before rise with the search
        _put(path, (), total())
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
