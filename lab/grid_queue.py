"""grid_queue - THE LADDER'S WAITING_FILE LIST OF THE SEARCH'S FINDS, KEPT IN A FILE (RB-828).

A find, and only a find, is put on the list with its family, setting, line, bar size, stop and the
count of tries it was picked from. The same find put on twice is kept once; a lead or a refusal is
refused by name, and a find with no tries is refused, since its luck could not be judged. The file
holds one line a find, in the order put on, and reading it back gives exactly what was put on.

`judge_kept` is the one caller from the per-ticker grind: each line's kept file is judged for each
of his stops apart, picking on the earlier two thirds of the line's bars and testing on the last
third, every trade after both legs' costs by the first rung's own rule; the plateau rule names the
centre, and a find goes on the list with the count of every row the file holds. A trade still open,
or straddling the cut, is counted in neither third.
The plateau is judged on the neighbourhood the family's wave declares (`lab/search_waves.py`):
other settings the file holds are tries only, and a file holding none of it is refused.
A setting with a half whose trades all gained the same is left out of the judging, still a try.
A line's file of another frame (`-1h`, `-4h`, `-1wk`) is judged alike on that frame's sealed
bars, named for the frame; a find on bars under an hour is a lead only, never listed.
`python -m lab.grid_queue` judges the data folder's grind on sealed prices; a file it cannot judge
is named with its reason, the rest still judged, and the command ends red.
A file judged is noted beside the list with its size and time, its prices, its
neighbourhood, a leg's cost and the version of every module the verdict reaches (`cell.RUNGS`), and
is not opened again while all stand and the list holds its finds.
"""

from __future__ import annotations

import copy
import hashlib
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
from desk.orders import Charges
from desk.spans import DAILY, Timed
from desk.store import Bar
from lab import grid_finds, grid_search, history_bars, rung, search_waves, universe
from lab.cell import RUNGS, Cell, Key, Trade
from lab.grid_finds import Found, Kind
from lab.grid_search import Priced, day_of
from lab.history_bars import SEALED_TO
from lab.plateau import Grid, Setting, Value
from lab.rung import Priced as Costed
from lab.rung import Verdict

#: The waiting list's file name in the data folder.
WAITING_FILE = "ladder_waiting.jsonl"

#: The family that names a cell when the caller gives none: only its name tells settings apart.
NAMING_FAMILY = "price_vs_ema_vs_time"

#: A closed trade: the bar it was bought on, the bar it was sold on, the two prices.
Made = tuple[int, int, Decimal, Decimal]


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


def _key(family: str, bars: Sequence[Priced]) -> str:
    """The key line the grind wrote at the head of its file (`grid_search.search`)."""
    return f"{family} {hashlib.sha256(repr(tuple(bars)).encode()).hexdigest()}"


def _verdict(
    base: Cell,
    key: str,
    setting: Setting,
    trades: Sequence[Made],
    bars: Sequence[Priced],
) -> Verdict:
    """The first rung's verdict on trades, each priced at both opens less both legs' costs. The
    cell is the family's own, named by the setting (`copy`: a name off the rule book's ranges
    is no rule the cell's constructor knows, and only its name tells a setting's cell apart)."""
    cell = copy.copy(base)
    object.__setattr__(cell, "strategy", f"{base.strategy}{setting}")
    costs = Charges(2 * Decimal(str(grid_search.LEG)), *(Decimal(0),) * 4)
    priced = tuple(
        Costed(
            Trade(day_of(bars[b]), day_of(bars[s])),
            1,
            Decimal(1),
            sold / bought,
            costs,
            (day_of(bars[b]), day_of(bars[s])),
            None,
        )
        for b, s, bought, sold in trades
    )
    return rung.verdict(Key(cell, "grid_queue", key), priced)


def _rows(file: Path, key: str) -> list[tuple[Setting, str, list[Made]]]:
    """The kept rows of a file written for these bars, each trade still open dropped; a file
    written for any other bars is refused."""
    with file.open(encoding="utf-8") as lines:
        if (head := json.loads(next(lines))) != key:
            raise ValueError(f"{file}: written for {head}, not {key}: not judged")
        return [
            (tuple(setting), stop, [_made(*trade) for trade in trades if trade[1] is not None])
            for line in lines
            for setting, stop, trades, *_ in json.loads(line)
        ]


def _made(bought: int, sold: int, paid: str, got: str) -> Made:
    """One closed trade as the grind kept it: its two bar numbers and its two prices."""
    return bought, sold, Decimal(paid), Decimal(got)


def _both(
    base: Cell, key: str, rows: Sequence[tuple[Setting, str, list[Made]]], bars: Sequence[Priced]
) -> dict[tuple[str, Setting], tuple[Verdict, Verdict]]:
    """Each setting under each stop judged twice: on the trades bought and sold before the cut
    at two thirds of the bars (the picking years) and on those bought after it (the later
    years); a trade across the cut counts in neither."""
    cut = len(bars) * 2 // 3
    return {
        (stop, setting): (
            _verdict(base, key, setting, _part(trades, cut, 0), bars),
            _verdict(base, key, setting, _part(trades, cut, 1), bars),
        )
        for setting, stop, trades in rows
    }


def _part(trades: Sequence[Made], cut: int, later: int) -> list[Made]:
    """The trades sold before the cut (0), or bought from it on (1)."""
    return [t for t in trades if (t[0] >= cut if later else t[1] < cut)]


def _unvarying(trades: Sequence[Made]) -> bool:
    """Two or more trades all gaining the same: the rung can find no spread to judge them by, so
    the setting could not be worked out and is left out."""
    return len(trades) > 1 and len({sold / bought for _, _, bought, sold in trades}) == 1


def _workable(trades: Sequence[Made], bars: Sequence[object]) -> bool:
    """Neither half's trades all gained the same."""
    cut = len(bars) * 2 // 3
    return not any(_unvarying(_part(trades, cut, n)) for n in (0, 1))


def halves(
    rows: Sequence[grid_search.Row], bars: Sequence[Bar], base: Cell | None = None
) -> dict[tuple[str, Setting], tuple[rung.Answer, rung.Answer]]:
    """The first rung's answer for each kept setting on the picking years and on the later years,
    after both legs' costs; a setting whose rows could not be worked out (refused, or a half
    whose trades all gained the same) is left out. The cell
    is the caller's, or the first family's on the first line of the universe."""
    cell = base or Cell(NAMING_FAMILY, universe.UNIVERSE[0], bars[0].day, bars[-1].day)
    kept = [
        (r.setting, r.stop, _closed(r))
        for r in rows
        if not r.refused and _workable(_closed(r), bars)
    ]
    return {k: (a.answer, b.answer) for k, (a, b) in _both(cell, "halves", kept, bars).items()}


def _closed(row: grid_search.Row) -> list[Made]:
    """The closed trades of a row, each still open dropped."""
    return [_made_of(t) for t in row.trades if t[1] is not None]


def _made_of(trade: grid_search.Trade) -> Made:
    """A closed trade of a row: its bars and prices, the sale known."""
    bought, sold, paid, got = trade
    if sold is None or got is None:
        raise ValueError(f"a trade bought on bar {bought} is still open: it has no sale")
    return bought, sold, paid, got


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
    """Judge each stop of one line's kept file apart, put each find on the list once and give
    the finds back."""
    family = file.stem.split("-")[0]
    grid_search.refuse_sealed(bars)
    key = _key(family, bars)
    rows = _rows(file, key)
    declared = set(search_waves.settings(family)) if family in search_waves.WAVES else set()
    near = [row for row in rows if row[0] in declared]
    if not near:
        raise ValueError(f"{file}: holds no setting of its neighbourhood: not judged")
    grid: Grid = search_waves.GRIDS[family]
    base = Cell(family, line, day_of(bars[0]), day_of(bars[-1]))
    both = _both(base, key, [row for row in near if _workable(row[2], bars)], bars)
    finds: list[Entry] = []
    for stop in dict.fromkeys(stop for _, stop, _ in near):
        picking = {setting: v[0] for (kept, setting), v in both.items() if kept == stop}
        later = {setting: v[1] for (kept, setting), v in both.items() if kept == stop}
        found = grid_finds.judge(grid, picking, later, timeframe)
        if found.kind is Kind.FIND and found.setting is not None:
            where = f"{line.venue}-{line.symbol}"
            finds.append(Entry(family, found.setting, where, timeframe, stop, len(rows)))
            add(
                path,
                found,
                family=family,
                line=where,
                timeframe=timeframe,
                stop=stop,
                tries=len(rows),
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
                prices[line, span] = _key("", bars)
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
