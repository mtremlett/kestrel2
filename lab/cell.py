"""cell - THE LADDER'S UNIT OF WORK: one strategy on one line over one window, and the record
of what it did there, keyed by the versions of the code and the bars that produced it.

The trades are the desk's own decisions. The fast grid engine (`lab/grid.py`) works them out
wherever it can; it holds what the desk's engine holds after every bar or it refuses, and a
cell it refuses is decided by the desk's own engine (that one rule's run), the same record
either way. The rule is shown every bar the line has up to the window's end, so the history
before the window warms it, and nothing after the end is read. A trade belongs to the window
it was bought in. The record holds days only: a price, a profit or a verdict is a later
rung's, and none is reported without its costs.

A cell names its line, not a symbol: one symbol can be two companies (BA is Boeing in New
York and BAE Systems in London), so the venue is part of what a cell is. Any line may be
studied, one of the research list as much as one of the twenty; studying it trades nothing.

Two records with the same key are the same result. The code version is every file of this
repository this module reaches through its imports, read once as the process loads it, so a key
never claims code the process is not running. The data version is every bar the rule read.

A rung makes something of a record (a verdict, a correction), and what it makes has a key of
its own (`Key.rung`): the record's, and every file the rung's module reaches. The first rung
reaches the desk's cost model, so a change of costs gives every verdict a new key and leaves
the trades theirs: only what a change touches is run again.
"""

from __future__ import annotations

import ast
import dataclasses
import hashlib
import os
import sys
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal, localcontext
from pathlib import Path
from typing import Any

import numpy as np

from desk.lines import Line
from desk.spans import DAILY, SPANS, Timed
from desk.store import Bar
from desk.strategy import ARITHMETIC, STRATEGIES, Action, Rule, _run
from lab import (
    grid,
    grid_bands_revert,
    grid_connors,
    grid_ema_reclaim,
    grid_ichimoku,
    grid_money_flow,
    grid_relvolume,
    grid_roc,
    grid_rsi_momentum,
    grid_rsi_range,
    grid_rsi_revert,
    grid_sar,
    grid_stoch_rsi,
    grid_volume,
    grid_zscore,
    rulebook,
)
from lab.block_trend import AdxOver
from lab.intraday_names import INTRADAY_NAMES
from lab.presets import STOP_BLOCKS, Overlay
from lab.spec import Holding, Reads, SpecRule

ROOT = Path(__file__).parents[1]
CELL = "lab.cell"  #: this module, the foot of the ladder


def searched(name: str) -> tuple[str, tuple[int, ...]] | None:
    """A searched family with one setting after it, `family[1,2,3]`, as the family and its whole
    numbers; any other name (a plain one, an unknown family, a setting not whole) is None."""
    head, bracket, rest = name.partition("[")
    if not bracket or head not in FAMILIES or not rest.endswith("]"):
        return None
    parts = rest[:-1].split(",")
    if not all(p.isascii() and p.isdigit() for p in parts):
        return None
    return head, tuple(int(p) for p in parts)


@dataclass(frozen=True, init=False)
class Cell:
    strategy: str
    line: Line  #: the ticker on its venue, with its facts
    start: date  #: the first day whose buys belong to the cell
    end: date  #: the last bar the rule is shown
    span: str  #: the bars' timeframe, one the store holds: a 1h result is never a daily one

    def __init__(
        self, strategy: str, line: Line, start: date, end: date, *, span: str = DAILY
    ) -> None:
        if not isinstance(line, Line):
            raise TypeError(f"a cell names a Line, not {type(line).__name__} {line!r}")
        if (
            strategy not in STRATEGIES
            and searched(strategy) is None
            and not (span != DAILY and strategy in INTRADAY_NAMES)
        ):
            rulebook.rule(strategy)  #: refuses a name the rule book does not know
        if span not in SPANS:
            raise ValueError(f"{span!r} is no span the store holds: one of {', '.join(SPANS)}")
        if end < start:
            raise ValueError(f"{line.symbol} on {line.venue}: a window that ends before it starts")
        made = (
            ("strategy", strategy),
            ("line", line),
            ("start", start),
            ("end", end),
            ("span", span),
        )
        for field, value in made:
            object.__setattr__(self, field, value)

    def __str__(self) -> str:
        on = f"{self.line.symbol} on {self.line.venue}"
        text = f"{self.strategy} on {on}, {self.start} to {self.end}"
        return text if self.span == DAILY else f"{text} ({self.span} bars)"


@dataclass(frozen=True)
class Trade:
    bought: date
    sold: date | None  #: None while still held at the window's end


@dataclass(frozen=True)
class Key:
    cell: Cell
    code: str  #: sha256 of the code that produced the record
    data: str  #: sha256 of every bar the rule was shown
    rates: str = ""  #: sha256 of the pound rates the cell read; empty where none were given

    def rung(self, module: str) -> Key:
        """The key of what the rung in that module makes of what this key names: its code is
        this key's and everything the rung's module reaches, the cost model with the rest."""
        if module not in RUNGS:
            raise ValueError(f"{module} is not a rung: no module of lab/ that reaches the cell")
        made = hashlib.sha256(f"{self.code}\n{RUNGS[module]}".encode()).hexdigest()
        return replace(self, code=made)


@dataclass(frozen=True)
class Record:
    key: Key
    bars: int  #: bars inside the window
    trades: tuple[Trade, ...]


#: what one walk of the tree saw in each folder under its root: its files and its folders
Listed = dict[str, tuple[set[str], set[str]]]


@dataclass
class Walk:
    """What one walk of the tree learns once: each file's imports, each folder's entries, each
    file's text. Shared by every module asked in the walk (R-GRID-7, grid-rungs-one-walk)."""

    graph: dict[str, set[str]] = dataclasses.field(default_factory=dict)
    listed: Listed = dataclasses.field(default_factory=dict)
    texts: dict[str, tuple[bytes, frozenset[str]]] = dataclasses.field(default_factory=dict)


def _listed(root: Path, folder: str, listed: Listed) -> tuple[set[str], set[str]]:
    """The files and folders in a folder under root, each folder listed once a walk (O352)."""
    if folder not in listed:
        parent, _, leaf = folder.rpartition("/")
        entries = (
            list(os.scandir(root / folder))
            if not folder or leaf in _listed(root, parent, listed)[1]
            else []
        )
        listed[folder] = (
            {entry.name for entry in entries if entry.is_file()},
            {entry.name for entry in entries if entry.is_dir()},
        )
    return listed[folder]


def _file(root: Path, name: str, listed: Listed) -> str | None:
    """The file under root that the dotted module name is loaded from, if it is one."""
    parts = name.split(".")
    for candidate in ("/".join(parts) + "/__init__.py", "/".join(parts) + ".py"):
        folder, _, leaf = candidate.rpartition("/")
        if leaf in _listed(root, folder, listed)[0]:
            return candidate
    return None


#: each file read, by its path: its size and modified time then, its text, the names it imports
_SEEN: dict[Path, tuple[tuple[int, int], bytes, frozenset[str]]] = {}
PINS = "requirements.txt"  #: the pinned dependencies, part of every code version
RACY_NS = 2_000_000_000  #: a file younger than this may change again within its time's tick


def _read(root: Path, path: str, walk: Walk) -> tuple[bytes, frozenset[str]]:
    """The file's text and imports, taken once a walk, however many modules ask for them."""
    if path not in walk.texts:
        walk.texts[path] = _parsed(root, path)
    return walk.texts[path]


def _statements(tree: ast.AST) -> Iterator[ast.AST]:
    """Every statement, however deep in blocks. An import is one, so no expression is walked: they
    are nine nodes in ten, and each spawned worker reads the whole tree as it starts."""
    waiting = [tree]
    while waiting:
        yield (node := waiting.pop())
        for block in ("body", "orelse", "finalbody", "handlers", "cases"):
            waiting += getattr(node, block, ())


def _parsed(root: Path, path: str) -> tuple[bytes, frozenset[str]]:
    """The file's text, a Windows line ending not a change, and the dotted names it imports, read
    again only when its size or modified time moves. A file modified within RACY_NS is read every
    time: an edit inside one tick of the file system's clock keeps both (O352)."""
    file = root / path
    stat = file.stat()
    stamp = (stat.st_size, stat.st_mtime_ns)
    if (seen := _SEEN.get(file)) is not None and seen[0] == stamp:
        return seen[1], seen[2]
    text, names = file.read_bytes(), set[str]()
    for node in _statements(ast.parse(text, path)) if path.endswith(".py") else ():
        if isinstance(node, ast.ImportFrom):
            if node.level:
                raise ValueError(f"{path}: a relative import the code version cannot follow")
            module = node.module or ""
            names |= {module} | {f"{module}.{alias.name}" for alias in node.names}
        elif isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
    read = (text.replace(b"\r\n", b"\n"), frozenset(names))
    if time.time_ns() - stat.st_mtime_ns > RACY_NS:
        _SEEN[file] = (stamp, *read)
    return read


def _files(root: Path, name: str, listed: Listed) -> set[str]:
    """The files under root loaded to import the dotted name: its packages', and its own."""
    parts = name.split(".")
    found = {_file(root, ".".join(parts[:n]), listed) for n in range(1, len(parts) + 1)}
    return {f for f in found if f is not None}


def _closure(root: Path, walk: Walk, start: set[str], out: set[str]) -> set[str]:
    """The files reachable from start through the graph, never entering a file in `out`."""
    seen, waiting, graph = set(), set(start), walk.graph
    while waiting:
        path = waiting.pop()
        seen.add(path)
        if path not in graph:
            names = _read(root, path, walk)[1]
            graph[path] = set().union(*(_files(root, name, walk.listed) for name in names))
        waiting |= graph[path] - seen - out
    return seen


def reached(root: Path, module: str = CELL, walk: Walk | None = None) -> tuple[str, ...]:
    """The module's file, its packages', and every file under root they reach through imports,
    except the files that reach the module in turn: they run it, they do not judge for it, so
    a change to a runner of the module is not a change to what it makes. `walk` is shared by
    callers that ask for many modules, so each file is parsed once (R-GRID-7)."""
    walk = Walk() if walk is None else walk
    if (own := _file(root, module, walk.listed)) is None:
        raise ValueError(f"{module}: no module of that name under {root}")
    graph = walk.graph
    start = _files(root, module, walk.listed)
    everything = _closure(root, walk, start, set())
    upward: set[str] = (
        set()
    )  # the files that reach the module, found walking the imports backwards once
    waiting = {own}
    while waiting:
        waiting = {p for p in everything if graph[p] & waiting} - upward
        upward |= waiting
    return tuple(sorted(_closure(root, walk, start, upward - start)))


def code_version(root: Path = ROOT, module: str = CELL, walk: Walk | None = None) -> str:
    """sha256 of the text of every file reached; a Windows line ending is not a change. A file
    whose size and modified time stand is not read again: an unchanged tree costs milliseconds.
    The root's pinned requirements and the running Python are read beside them: a new numpy
    or a new interpreter changes every result (B5)."""
    walk = Walk() if walk is None else walk
    digest = hashlib.sha256(sys.version.encode() + b"\0")
    pins = (PINS,) if (root / PINS).is_file() else ()
    for path in (*reached(root, module, walk), *pins):
        digest.update(_read(root, path, walk)[0] + b"\0")
    return digest.hexdigest()


def rungs(root: Path = ROOT, walk: Walk | None = None) -> dict[str, str]:
    """The code version of each rung: a module of lab/ that reaches this one, whose trades
    it makes something of. One walk for all of them: each folder listed, each file read once."""
    walk = Walk() if walk is None else walk
    own = _file(root, CELL, walk.listed)
    held = _listed(root, "lab", walk.listed)[0]
    names = [f"lab.{leaf[:-3]}" for leaf in sorted(held) if leaf.endswith(".py") and leaf[0] != "_"]
    upon = [name for name in names if name != CELL and own in reached(root, name, walk)]
    return {name: code_version(root, name, walk) for name in upon}


#: The code this process loaded, read once as it loads it: this module's, and each rung's,
#: so no key claims a cost model or a rung edited on disk since. One graph: each file parsed once.
_WALK = Walk()
LOADED = code_version(ROOT, CELL, _WALK)
RUNGS = rungs(ROOT, _WALK)


def _data_version(bars: Sequence[Bar]) -> str:
    rows = [f"{b.day!s},{b.open!s},{b.high!s},{b.low!s},{b.close!s},{b.volume!s}\n" for b in bars]
    return hashlib.sha256("".join(rows).encode()).hexdigest()


#: Each (line, end) hashed once: the bars object it was hashed from, its length, the digest.
#: Another bars object for the same line (a placebo's) is not the same bars: it is hashed again,
#: and the memo keeps only the last bars' entries.
_HASHED: dict[tuple[Line, date, str], tuple[Sequence[Bar], int, str]] = {}


def _version(cell: Cell, bars: Sequence[Bar], read: Sequence[Bar]) -> str:
    """The data version of `read`, the bars shown up to the cell's end, hashed once per
    (line, end) while the same bars are asked about; the digest is the same as hashing anew."""
    at = (cell.line, cell.end, cell.span)
    memo = _HASHED.get(at)
    if memo is not None and memo[0] is bars and memo[1] == len(bars):
        return memo[2]
    version = _data_version(read)
    if any(held[0] is not bars for held in _HASHED.values()):
        _HASHED.clear()  #: a worker holds one line's prices at a time (pattern 26)
    _HASHED[at] = (bars, len(bars), version)
    return version


#: The last line's grid prices, kept with the bars object and end they came from (pattern 26).
_PRICED: list[tuple[Sequence[Bar], date, grid.Prices]] = []
Priced = Callable[[], grid.Prices] | None


def _prices(cell: Cell, bars: Sequence[Bar], read: Sequence[Bar]) -> grid.Prices:
    """The grid's whole-step prices of `read`, made once for the five rules, then reused."""
    if not (_PRICED and _PRICED[0][0] is bars and _PRICED[0][1] == cell.end):
        _PRICED[:] = [(bars, cell.end, grid.prices(read))]
    return _PRICED[0][2]


def _rule(cell: Cell, fed: bool) -> Callable[[], Rule]:
    """The rule a cell runs. A ratio row given its feed runs as its spec reads it, even
    where a Python port of the author's rule (one that needs the counts itself) shares the name.
    A variant (`row[settings]`) is already a SpecRule of its own settings: no lookup."""
    spec = rulebook.specs().get(cell.strategy)
    if not fed or spec is None or spec.reads is Reads.OWN:
        return rulebook.rule(cell.strategy)
    return lambda: SpecRule(spec)


def _held(cell: Cell, bars: Sequence[Bar], fed: bool = False, prices: Priced = None) -> list[bool]:
    """Whether the rule is in the market after each bar: the grid's answer, and the desk's
    own engine's, for this one rule alone, wherever the grid refuses to give one (S9)."""
    if cell.strategy in STRATEGIES:
        with suppress(grid.TooClose):  #: floating point cannot call it: the desk's engine does
            held: list[bool] = grid.held(
                cell.strategy, (prices or (lambda: grid.prices(bars)))()
            ).tolist()
            return held
    #: the desk's engine: an eponymous rule has no array form, and one of the five is built as
    #: `decide` builds it, with no rule book read
    make = STRATEGIES.get(cell.strategy) or _rule(cell, fed)
    held, now = [], False
    with localcontext(ARITHMETIC):
        for decision in _run(cell.strategy, make(), cell.line.symbol, bars):
            now = decision.action is Action.BUY or (now and decision.action is not Action.SELL)
            held.append(now)
    return held


#: The families the fast engine answers for many settings at once, searched by `grid_search`.
def _turned(held: grid.Bools) -> tuple[grid.Bools, grid.Bools]:
    """Enter on the bar a rule first turns in; stay while it stays in."""
    return held & ~np.c_[np.zeros(len(held), dtype=np.bool_), held[:, :-1]], held


def _roc(p: grid.Prices, settings: Sequence[tuple[int, ...]]) -> tuple[grid.Bools, grid.Bools]:
    """Rate of change: (length, level)."""
    return _turned(grid_roc.held(p.close, [(n, level) for n, level in settings]))


def _ichimoku(p: grid.Prices, settings: Sequence[tuple[int, ...]]) -> tuple[grid.Bools, grid.Bools]:
    """Ichimoku: (short, middle, long)."""
    return _turned(grid_ichimoku.held(p.high, p.low, p.close, [(a, b, c) for a, b, c in settings]))


def _sar(p: grid.Prices, settings: Sequence[tuple[int, ...]]) -> tuple[grid.Bools, grid.Bools]:
    """Parabolic SAR: (step, ceiling), each in hundredths."""
    step, ceiling = (np.array([s[k] / 100 for s in settings]) for k in (0, 1))
    return _turned(grid_sar.parabolic_long(p.high, p.low, p.close, step, ceiling).T)


def _obv(p: grid.Prices, settings: Sequence[tuple[int, ...]]) -> tuple[grid.Bools, grid.Bools]:
    """On-balance volume: (average length). Volume missing or below nothing is refused."""
    return _turned(grid_volume.obv_held("line", p.close, p.volume, [n for (n,) in settings]))


Family = Callable[[grid.Prices, Any], tuple[grid.Bools, grid.Bools]]


def _called(answer: tuple[grid.Bools, grid.Bools, grid.Bools]) -> tuple[grid.Bools, grid.Bools]:
    """A file's buy, stay and doubt: a bar floating point cannot call goes to the desk's engine."""
    enter, stay, unsure = answer
    if unsure.any():
        raise grid.TooClose("a bar floating point cannot call")
    return enter, stay


def _z_score(p: grid.Prices, settings: Sequence[tuple[int, ...]]) -> tuple[grid.Bools, grid.Bools]:
    """Z-score: (length, entry, exit), both deviations in tenths."""
    tenths = [(n, Decimal(i).scaleb(-1), Decimal(o).scaleb(-1)) for n, i, o in settings]
    return _called(grid_zscore.family(p.close, tenths))


def _closes(own: Callable[..., tuple[grid.Bools, grid.Bools, grid.Bools]]) -> Family:
    """A family of its own file that reads the closes alone, its settings as the file takes them."""

    def run(p: grid.Prices, settings: Sequence[tuple[int, ...]]) -> tuple[grid.Bools, grid.Bools]:
        return _called(own(p.close, settings))

    return run


def _money_flow(
    p: grid.Prices, settings: Sequence[tuple[int, ...]]
) -> tuple[grid.Bools, grid.Bools]:
    """Money flow: (length, buy, sell). Volume missing or below nothing is refused."""
    spans = [(n, a, b) for n, a, b in settings]
    return _called(grid_money_flow.family(p.high, p.low, p.close, p.volume, spans, line="line"))


def _heavy_volume(
    p: grid.Prices, settings: Sequence[tuple[int, ...]]
) -> tuple[grid.Bools, grid.Bools]:
    """Heavy-volume breakout: (volume length, multiple in tenths, high length); his stops sell.
    Volume missing or below nothing is refused."""
    spans = [(n, tenths / 10, h) for n, tenths, h in settings]
    fires = grid_relvolume.breakout_fires("line", p.high, p.close, p.volume, spans)
    return fires, np.ones_like(fires)


def _double_seven(
    p: grid.Prices, settings: Sequence[tuple[int, ...]]
) -> tuple[grid.Bools, grid.Bools]:
    """Double seven: (entry days, exit days)."""
    return _called(grid_connors.double_seven(p.close, settings, p.whole))


def _three_day(
    p: grid.Prices, settings: Sequence[tuple[int, ...]]
) -> tuple[grid.Bools, grid.Bools]:
    """Three lower highs and lows: (run days, exit days)."""
    return _called(grid_connors.three_day_high_low(p.high, p.low, p.close, settings, p.whole))


def _two_day_rsi(
    p: grid.Prices, settings: Sequence[tuple[int, ...]]
) -> tuple[grid.Bools, grid.Bools]:
    """Two-day RSI dip: (RSI to buy under, exit days)."""
    return _called(grid_connors.two_day_rsi(p.close, settings, p.whole))


def _percent_b(
    p: grid.Prices, settings: Sequence[tuple[int, ...]]
) -> tuple[grid.Bools, grid.Bools]:
    """Percent b dip: (low point, run days, high point)."""
    return _called(grid_connors.percent_b(p.close, settings, p.whole))


def _bands_ema(p: grid.Prices, settings: Sequence[tuple[int, ...]]) -> tuple[grid.Bools, grid.Bools]:
    """Bollinger band mean reversion with its EMA: (band length, deviations in tenths, EMA length).
    Each EMA is the grid's own average, seeded with the plain mean of its first closes."""
    averages = grid._averages(p.close, [trend for _, _, trend in settings])
    rows = [(n, float(k), trend) for n, k, trend in settings]
    return _called(grid_bands_revert.ema_family(p.close, averages, rows))


def _tenths(rule: Family, at: int) -> Family:
    """A family whose setting number `at` is a decimal: the search lists it in tenths."""

    def run(p: grid.Prices, settings: Sequence[tuple[int, ...]]) -> tuple[grid.Bools, grid.Bools]:
        return rule(p, [(*s[:at], Decimal(s[at]).scaleb(-1), *s[at + 1 :]) for s in settings])

    return run


def _stacked(
    p: grid.Prices, settings: Sequence[tuple[int, Decimal]]
) -> tuple[grid.Bools, grid.Bools]:
    """SuperTrend: (length, multiple), each setting its own rule of the desk's."""
    enter, stay = zip(*(grid.supertrend(p, n, m) for n, m in settings), strict=True)
    return np.array(enter), np.array(stay)


FAMILIES: dict[str, Family] = {
    "super_trend": _tenths(_stacked, 1),
    "obv": _obv,
    "rel_volume_breakout": _heavy_volume,
    "ema_cross": grid.ema_cross,
    "triple_ema_stack": grid.triple_ema_stack,
    "price_vs_ema_vs_time": grid.price_vs_ema_vs_time,
    "donchian_breakout": grid.donchian_breakout,
    "keltner_breakout": _tenths(grid.keltner_breakout, 2),
    "bb_squeeze_breakout": _tenths(grid.bb_squeeze_breakout, 2),
    "macd_zero_cross": grid.macd_zero_cross,
    "cci_trend": grid.cci_trend,
    "cci_mean_revert": grid.cci_mean_revert,
    "rsi_trend_50": grid.rsi_trend_50,
    "ema_distance_revert": _tenths(grid.ema_distance_revert, 1),
    "williams_r": grid.williams_r,
    "connors_double_7": _double_seven,
    "connors_three_day_high_low": _three_day,
    "connors_rsi2": _two_day_rsi,
    "connors_percent_b": _percent_b,
    "roc": _roc,
    "ichimoku": _ichimoku,
    "parabolic_sar": _sar,
    "z_score_mean_revert": _z_score,
    "rsi_range_grid": _closes(grid_rsi_range.family),
    "stoch_rsi_revert": _closes(grid_stoch_rsi.family),
    "stoch_rsi_two_lengths": _closes(grid_stoch_rsi.family),
    "mfi_revert": _money_flow,
    "rsi_mean_revert": _closes(grid_rsi_revert.family),
    "ema_pullback_reclaim": _closes(grid_ema_reclaim.family),
    "rsi_momentum_ema": _closes(grid_rsi_momentum.family),
    "bbands_mean_revert": _closes(grid_bands_revert.family),
    "bbands_ema_revert": _tenths(_bands_ema, 1),
}
Decided = (
    list[tuple[int, int | None]] | str
)  #: the bars each buy and sale was decided on, or why not


def _stopped(rule: tuple[grid.Bools, grid.Bools], p: grid.Prices, stop: Overlay) -> Decided:
    """One setting's trades under one of his stops, or why floating point could not call them."""
    try:
        return grid.trades(grid.overlaid(rule, p, stop))
    except grid.TooClose as fault:
        return str(fault)


def _strong(bars: Sequence[Bar | Timed], adx: tuple[int, int]) -> grid.Bools:
    """Whether the lab's bar-by-bar trend-strength filter (length, level) holds after each bar."""
    if adx[0] < 1:
        raise ValueError(f"ADX length {adx[0]} is under one")
    block = AdxOver(*adx)
    seen = (Bar(date.min, b.open, b.high, b.low, b.close, 0) for b in bars)
    return np.array([block.see(b, holding=False) for b in seen], dtype=np.bool_)


def family(
    name: str,
    bars: Sequence[Bar | Timed],
    settings: Sequence[tuple[int, ...]],
    adx: tuple[int, int] | None = None,
) -> list[dict[Overlay, Decided]]:
    """Each setting's trades under each of his stops, from the fast engine, the one reader of its
    arrays (canon B2); a batch floating point cannot call is tried one by one. With `adx` (length,
    level) it buys only after a bar whose trend strength stands over the level."""
    strong = None if adx is None else _strong(bars, adx)
    p = grid.prices(bars)
    try:
        enter, stay = FAMILIES[name](p, settings)
    except grid.TooClose as fault:
        if len(settings) > 1:
            more = () if adx is None else (adx,)
            return [row for one in settings for row in family(name, bars, [one], *more)]
        return [dict.fromkeys(STOP_BLOCKS, str(fault))]
    if strong is not None:
        enter = enter & strong
    return [
        {s: _stopped((enter[n], stay[n]), p, s) for s in STOP_BLOCKS} for n in range(len(settings))
    ]


def under_stops(
    bars: Sequence[Bar | Timed], rules: Sequence[tuple[grid.Bools, grid.Bools]]
) -> list[dict[Overlay, Decided]]:
    """Each already worked rule's trades under each of his stops, from the fast engine."""
    try:
        p = grid.prices(bars)
    except grid.TooClose as fault:
        return [dict.fromkeys(STOP_BLOCKS, str(fault)) for _ in rules]
    return [{s: _stopped(rule, p, s) for s in STOP_BLOCKS} for rule in rules]


def _nights(cell: Cell, bars: Sequence[Bar]) -> tuple[Trade, ...]:
    """An overnight rule is flat at every close and sold at the next open, so each close it
    buys at is a trade of its own: bought that day, sold the day after (None on the last bar)."""
    rule = rulebook.rule(cell.strategy)()
    with localcontext(ARITHMETIC):
        wanted = [bar.day for bar in bars if rule.step(bar, False)]
    after = dict(zip([bar.day for bar in bars], [bar.day for bar in bars[1:]], strict=False))
    return tuple(Trade(day, after.get(day)) for day in wanted if day >= cell.start)


def _trades(
    cell: Cell, bars: Sequence[Bar], fed: bool = False, prices: Priced = None
) -> tuple[Trade, ...]:
    spec = rulebook.specs().get(cell.strategy.partition("[")[0])
    if spec is not None and spec.holding is not Holding.NEXT_OPEN:
        return _nights(cell, bars)
    held = _held(cell, bars, fed, prices)
    #: the days it went in or came out, by turns: it starts out, so a buy comes first
    before = [False, *held[:-1]]
    turns = [bar.day for bar, now, was in zip(bars, held, before, strict=True) if now != was]
    pairs = zip(turns[::2], [*turns[1::2], None], strict=False)
    return tuple(Trade(bought, sold) for bought, sold in pairs if bought >= cell.start)


def shown(cell: Cell, bars: Sequence[Bar]) -> tuple[Bar, ...]:
    """The bars the rule is shown: the line's, oldest first, up to the window's end."""
    if any(later.day <= bar.day for bar, later in zip(bars, bars[1:], strict=False)):
        raise ValueError(f"{cell}: bars not one a day, oldest first")
    return tuple(bar for bar in bars if bar.day <= cell.end)


def _decided(cell: Cell, bars: Sequence[Bar], feed: Sequence[Bar] | None) -> tuple[Bar, ...]:
    """The bars the rule decides on, up to the window's end: the line's own, or for a row
    declared on ratio bars the line's close over the feed's (its named index line's bars, day
    by day), or the feed itself (`lab.spec.ratio_bars` of the breadth counts). Trades are days,
    so they land at the line's own prices whichever bars decided them."""
    spec = rulebook.specs().get(cell.strategy.partition("[")[0])
    reads = spec.reads if spec else None
    if feed is not None and reads in (None, Reads.OWN):
        raise ValueError(f"{cell}: a feed is given to a ratio row only")
    if feed is None and reads in (Reads.RATIO, Reads.BREADTH):
        raise ValueError(f"{cell}: a ratio row reads {reads.value} bars, given a feed of none")
    own = shown(cell, bars)
    if feed is None:
        return own
    if reads is Reads.BREADTH:
        return shown(cell, feed)
    index = {bar.day: bar.close for bar in shown(cell, feed)}
    return tuple(_over(bar, index[bar.day]) for bar in own if bar.day in index)


def _over(bar: Bar, divisor: Decimal) -> Bar:
    """The bar's close over the divisor, as every price of a bar."""
    ratio = bar.close / divisor
    return replace(bar, open=ratio, high=ratio, low=ratio, close=ratio)


def _rates_version(cell: Cell, rates: Mapping[date, Decimal] | None) -> str:
    """The hash of the pound rates of the cell's window, day by day: a pound line reads none."""
    if rates is None or cell.line.currency == "GBP":
        return ""
    rows = (f"{day} {rates[day]}" for day in sorted(rates) if cell.start <= day <= cell.end)
    return hashlib.sha256("\n".join(rows).encode()).hexdigest()


def key(
    cell: Cell,
    bars: Sequence[Bar],
    feed: Sequence[Bar] | None = None,
    rates: Mapping[date, Decimal] | None = None,
) -> Key:
    """The key the cell's record from these bars would carry, without running the rule."""
    return _keyed(cell, bars, feed, _decided(cell, bars, feed), rates)


def _keyed(
    cell: Cell,
    bars: Sequence[Bar],
    feed: Sequence[Bar] | None,
    read: Sequence[Bar],
    rates: Mapping[date, Decimal] | None = None,
) -> Key:
    """The key for the bars the rule decided on: hashed once per line while they are the line's
    own, anew while they are a ratio's."""
    data = _data_version(read) if feed is not None else _version(cell, bars, read)
    return Key(cell, LOADED, data, _rates_version(cell, rates))


def run(
    cell: Cell,
    bars: Sequence[Bar],
    feed: Sequence[Bar] | None = None,
    rates: Mapping[date, Decimal] | None = None,
) -> Record:
    """The cell's record from the line's bars, oldest first; bars after its end are not read.
    A ratio row also takes its feed (see `_decided`) and its key carries the feed's data."""
    if cell.span != DAILY:
        raise ValueError(f"{cell}: run reads daily bars only, never the {cell.span} bars it names")
    read = _decided(cell, bars, feed)
    inside = sum(1 for bar in read if bar.day >= cell.start)
    if not inside:
        raise ValueError(f"{cell}: no bars in the window")
    made = (lambda: _prices(cell, bars, read)) if feed is None else None
    return Record(
        _keyed(cell, bars, feed, read, rates), inside, _trades(cell, read, feed is not None, made)
    )
