"""grid_queue - THE LADDER'S WAITING_FILE LIST OF THE SEARCH'S FINDS, KEPT IN A FILE (RB-828).

A find, and only a find, is put on the list with its family, setting, line, bar size, stop and the
count of tries it was picked from. The same find put on twice is kept once; picked again from more
tries, it waits under the larger count alone, a new name the board has yet to answer. A lead or a
refusal is refused by name, and a find with no tries is refused, since its luck could not be judged.
The file is only ever added to, and is read back in the order the finds were first put on. The
board is asked a find by its `name`, which says all of it, its tries too (`find_row`).

`judge_kept` is the one caller from the per-ticker grind: each line's kept file is judged for each
of his stops apart, picking on the earlier two thirds of the line's bars and testing on the last
third, every trade after both legs' costs by the first rung's own rule. The plateau rule names the
centre on the family's `declared` grid, never on the settings that happened to be tried, so two
far-apart ones are no neighbours. A find goes on with the count of every try of the whole search,
on every line of every family, for it was picked from them all: as the search goes on, each run
raises every find on the list to the count of that day, whatever its file
says since. A trade still open, or straddling
the cut, is counted in neither third. A file named for a time frame (`-1h`) is judged on its bars.
`python -m lab.grid_queue` judges the data folder's grind on sealed prices, each file once at each
size under the same code, so a stopped run carries on; a file it cannot judge is named with its
reason, the rest still judged, and the command ends red.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import sys
from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal
from fractions import Fraction
from functools import cache
from itertools import product
from pathlib import Path

from desk import bars as store
from desk.lines import Line
from desk.orders import Charges
from desk.spans import Timed
from desk.store import Bar
from lab import grid_finds, grid_search, grind_tries, history_bars, plateau, rung, universe
from lab.cell import Cell, Key, Trade
from lab.grid_finds import Found, Kind
from lab.grid_search import Priced, day_of
from lab.history_bars import SEALED_TO
from lab.plateau import Grid, Setting, Value
from lab.rung import Priced as Costed
from lab.rung import Verdict

#: The waiting list's file name in the data folder.
WAITING_FILE = "ladder_waiting.jsonl"

#: What was said of each kept file, a line a file: its name, the size it had, the answer and this
#: mark that the line is whole. The file is named for the code that said it.
JUDGED_FILE = "grind_judged-{}.tsv"
LINE_WHOLE = "."

FIND_HEAD = "find-"  #: how the name of every find begins, and of nothing else on the board

CANNOT_STAND = "no plateau can stand yet: no setting has every neighbour of its declared grid tried"

#: The family that names every cell: only its name tells settings apart.
NAMING_FAMILY = "price_vs_ema_vs_time"

#: What reading a line whole but not of the shape it was written in raises.
ODD = (ValueError, TypeError, ArithmeticError, LookupError)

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

    @property
    def name(self) -> str:
        """The one name the ladder's board is asked it by."""
        setting = ".".join(map(str, self.setting))
        parts = (self.family, setting, self.line, self.timeframe, self.stop, self.tries)
        return FIND_HEAD + "-".join(map(str, parts))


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
    """Put a find on the list, once at its largest count of tries; a lead, a refusal or a find with
    no tries is refused."""
    if found.kind is not Kind.FIND or found.setting is None:
        raise ValueError(f"{family} {line}: a {found.kind.value} is not put on: {found.reason}")
    if tries < 1:
        raise ValueError(f"{family} {line}: tries {tries} - a find's luck cannot be judged")
    entry = Entry(family, found.setting, line, timeframe, stop, tries)
    if any(replace(entry, tries=old.tries) == old and old.tries >= tries for old in waiting(path)):
        return
    values = [v if isinstance(v, int) else str(v) for v in found.setting]
    row: list[object] = [family, values, line, timeframe, stop, tries]
    with path.open("a", encoding="utf-8") as kept:
        kept.write("\n" + json.dumps(row))  #: begun anew after one cut short


def waiting(path: Path) -> tuple[Entry, ...]:
    """The list read back, in order, each find once under the most tries it was picked from; a line
    cut short, or one that is no find, is named and passed over; no file is empty."""
    if not path.exists():
        return ()
    with path.open(encoding="utf-8") as kept:
        rows = list(grind_tries.whole(path, kept))
    most: dict[Entry, int] = {}
    for row in rows:
        try:
            f, s, ln, tf, st, n = row
            find = Entry(f, _value_back(s), ln, tf, st, 0)
            most[find] = max(n, most.get(find, 0))
        except ODD as fault:  # told by name here: one odd line never stops the rest
            sys.stderr.write(f"passed over {path}, no find: {row}: {fault}\n")
    return tuple(replace(find, tries=n) for find, n in most.items())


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


Rows = list[tuple[Setting, str, list[Made]]]


def _rows(file: Path, family: str, grid: Grid) -> tuple[str, Rows]:
    """The file's key and its rows on the grid, each trade still open dropped; a file whose key
    names another family is refused."""
    on = [set(values) for values in grid]
    with file.open(encoding="utf-8") as lines:
        if (head := str(json.loads(next(lines, "")))).partition(" ")[0] != family:
            raise ValueError(f"{file}: written for {head}, not {family}: not judged")
        return head, [
            (tuple(setting), stop, [_made(*trade) for trade in trades if trade[1] is not None])
            for line in lines
            for setting, stop, trades, *_ in json.loads(line)
            if all(value in values for value, values in zip(setting, on, strict=True))
        ]


@cache
def declared(family: str) -> Grid:
    """The grid a family's plateau is read on, known before any result: each parameter's values in
    the search's whole range, lowest first, one closer than the plateau rule's least step to the
    one before it left out, as that rule asks."""
    if family not in grid_search.WHOLE_RANGES:
        raise ValueError(f"{family} is no family the search walks")
    grid: list[list[Value]] = []
    for tried in zip(*grid_search.WHOLE_RANGES[family], strict=True):
        values: list[Value] = []
        for value in sorted(set(tried) - {0}):
            if not values or value >= Fraction(values[-1]) * (1 + Fraction(plateau.STEP)):
                values.append(value)
        grid.append(values)
    return grid


def _may_stand(grid: Grid, tried: Collection[Setting]) -> bool:
    """Whether some tried setting has every neighbour tried: without one no plateau can stand,
    whatever they earned, and no bar need be read."""
    ranks = [{value: n for n, value in enumerate(values)} for values in grid]
    places = {tuple(rank[v] for v, rank in zip(s, ranks, strict=True)) for s in tried}
    moves = list(product((-1, 0, 1), repeat=len(grid)))
    return any(
        all(tuple(p + m for p, m in zip(place, move, strict=True)) in places for move in moves)
        for place in places
    )


def _made(bought: int, sold: int, paid: str, got: str) -> Made:
    """One closed trade as the grind kept it: its two bar numbers and its two prices."""
    return bought, sold, Decimal(paid), Decimal(got)


def _both(
    base: Cell, key: str, rows: Rows, bars: Sequence[Priced]
) -> dict[tuple[str, Setting], tuple[Verdict, Verdict]]:
    """Each setting under each stop judged twice: on the trades bought and sold before the cut
    at two thirds of the bars (the picking years) and on those bought after it (the later
    years); a trade across the cut counts in neither, and a setting with a half whose trades all
    gained the same could not be worked out and is left out, as one never tried."""
    cut = len(bars) * 2 // 3
    return {
        (stop, setting): (
            _verdict(base, key, setting, _part(trades, cut, 0), bars),
            _verdict(base, key, setting, _part(trades, cut, 1), bars),
        )
        for setting, stop, trades in rows
        if not any(_unvarying(_part(trades, cut, n)) for n in (0, 1))
    }


def _part(trades: Sequence[Made], cut: int, later: int) -> list[Made]:
    """The trades sold before the cut (0), or bought from it on (1)."""
    return [t for t in trades if (t[0] >= cut if later else t[1] < cut)]


def _unvarying(trades: Sequence[Made]) -> bool:
    """Two or more trades all gaining the same: the rung can find no spread to judge them by, so
    the setting could not be worked out and is left out."""
    return len(trades) > 1 and len({sold / bought for _, _, bought, sold in trades}) == 1


def halves(
    rows: Sequence[grid_search.Row], bars: Sequence[Bar], base: Cell | None = None
) -> dict[tuple[str, Setting], tuple[rung.Answer, rung.Answer]]:
    """The first rung's answer for each kept setting on the picking years and on the later years,
    after both legs' costs; a setting whose rows could not be worked out (refused, or a half
    whose trades all gained the same) is left out. The cell
    is the caller's, or the first family's on the first line of the universe."""
    cell = base or Cell(NAMING_FAMILY, universe.UNIVERSE[0], bars[0].day, bars[-1].day)
    kept: Rows = [(r.setting, r.stop, _closed(r)) for r in rows if not r.refused]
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


Reader = Callable[[Line], Sequence[Priced]]  #: a line's bars of one time frame


@cache
def walked() -> dict[str, Line]:
    """Every line the search walks, his own and then the research list's, by venue and symbol."""
    return {f"{ln.venue}-{ln.symbol}": ln for ln in (*universe.UNIVERSE, *universe.WATCHLIST)}


def _asked(file: Path, frames: Collection[str]) -> tuple[str, Line, str]:
    """A kept file's family, line and time frame, read from its name: a dash in the line's own name
    (BRK-B) is no time frame; a line the desk does not list is refused."""
    family, venue, *rest = file.stem.split("-")
    timeframe = rest.pop() if len(rest) > 1 and rest[-1] in frames else store.DAILY
    if (said := "-".join((venue, *rest))) not in walked():
        raise ValueError(f"{file}: {said} is no line the search walks")
    return family, walked()[said], timeframe


def _judge_file(
    file: Path, reader: Reader, path: Path, asked: tuple[str, Line, str], tries: Callable[[], int]
) -> str:
    """Judge each stop of one kept file apart and put each find on the list once; what was said."""
    family, line, timeframe = asked
    grid = declared(family)
    key, rows = _rows(file, family, grid)
    if not _may_stand(grid, {setting for setting, _, _ in rows}):
        return CANNOT_STAND
    bars = reader(line)
    grid_search.refuse_sealed(bars)
    if key != (ours := _key(family, bars)):
        raise ValueError(f"{file}: written for {key}, not {ours}: not judged")
    both = _both(Cell(NAMING_FAMILY, line, day_of(bars[0]), day_of(bars[-1])), key, rows, bars)
    said = []
    for stop in dict.fromkeys(stop for stop, _ in both):
        picking = {setting: v[0] for (kept, setting), v in both.items() if kept == stop}
        later = {setting: v[1] for (kept, setting), v in both.items() if kept == stop}
        found = grid_finds.judge(grid, picking, later, timeframe)
        said.append(found.kind.value)
        if found.kind is Kind.FIND:
            where = {"line": f"{line.venue}-{line.symbol}", "timeframe": timeframe, "stop": stop}
            add(path, found, family=family, tries=tries(), **where)
    return next((k.value for k in Kind if k.value in said), Kind.REFUSED.value)


def _code() -> str:
    """A digest of all that says what a file is told: the first rung, the plateau rule, the rule of
    a find, this file, the ranges and the cost of a leg. A change of any asks every file again."""
    told = hashlib.sha256(repr((grid_search.WHOLE_RANGES, grid_search.LEG)).encode())
    for module in ("rung", "plateau", "grid_finds", "grid_queue"):
        told.update(Path(__file__).with_name(f"{module}.py").read_bytes())  # bounded: a source file
    return told.hexdigest()[:16]


def _kept(judged: Path) -> dict[str, tuple[int, str]]:
    """What was said of each file, at its size; a line a stopped run left unended is not read."""
    if not judged.is_file():
        return {}
    with judged.open(encoding="utf-8") as lines:
        rows = [line.rstrip("\n").split("\t") for line in lines]
    good = (row for row in rows if len(row) == 4 and row[3] == LINE_WHOLE and row[1].isdecimal())
    return {row[0]: (int(row[1]), row[2]) for row in good}


def judge_kept(
    folder: Path, bars_of: Reader, path: Path, frames_of: Mapping[str, Reader] | None = None
) -> tuple[dict[str, str], Counter[str]]:
    """Judge each kept file new or grown since it was last judged and put each find on the list:
    each file that cannot be judged, with its reason, and how many were said to be what."""
    frames = {store.DAILY: bars_of, **(frames_of or {})}
    judged = path.with_name(JUDGED_FILE.format(_code()))
    known, refused = _kept(judged), dict[str, str]()
    tries = cache(lambda: grind_tries.tries(folder))
    files = {file.name: file for file in folder.glob("*.jsonl")}
    for name in sorted(files, key=lambda name: (name.partition("-")[2], name)):
        file, size = files[name], files[name].stat().st_size
        if known.get(name, (None, ""))[0] == size:
            continue
        try:
            asked = _asked(file, frames)
            said = _judge_file(file, frames[asked[2]], path, asked, tries)
        except ODD as fault:  # told by name below and in main's red end, never dropped
            refused[name] = str(fault) or type(fault).__name__
            continue
        known[name] = size, said
        with judged.open("a", encoding="utf-8") as out:  #: begun anew after one cut short
            out.write("\n" + "\t".join((name, str(size), said, LINE_WHOLE)))
    for old in waiting(path):  #: its file grown or not; a pooled find has its own count
        if old.line in walked() and tries() > old.tries:
            where = {"line": old.line, "timeframe": old.timeframe, "stop": old.stop}
            again = Found(Kind.FIND, old.setting, "the search has gone on")
            add(path, again, family=old.family, tries=tries(), **where)
    return refused, Counter(answer for _, answer in known.values())


def _sealed(read: Callable[[Line], Sequence[object]]) -> Reader:
    """A time frame's reader held to the sealed year."""
    return lambda line: [
        bar for bar in read(line) if isinstance(bar, Timed) and day_of(bar) <= SEALED_TO
    ]


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.grid_queue`: judge the grind's folder on sealed prices, say each file refused,
    the count of each answer and the finds the list holds; red if any refused."""
    if argv:
        raise ValueError(f"{list(argv)}: the command takes no arguments")
    home = Path(env["KESTREL2_DATA"])
    path = home / WAITING_FILE
    frames = {
        n: _sealed(history_bars.reader(home, n)) for n in grind_tries.FRAMES if n != store.DAILY
    }
    daily = history_bars.reader(home, sealed=True)
    refused, said = judge_kept(home / "grind", daily, path, frames)
    for name, reason in refused.items():
        sys.stdout.write(f"refused {name}: {reason}\n")
    for answer, count in said.most_common():
        sys.stdout.write(f"{count} files: {answer}\n")
    sys.stdout.write(f"the ladder's waiting list holds {len(waiting(path))} find(s)\n")
    return 1 if refused else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
