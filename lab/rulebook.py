"""rulebook - THE LAB'S ONE LIST OF RULES BY NAME: the desk's five (`desk.strategy.STRATEGIES`),
their variants (`desk.strategy.VARIANTS`) and every rule of every `desk/eponymous_*.py`,
found by the folder, each file naming its rules in an `EPONYMOUS` mapping of name to class.

Only the five are the A-GATE's candidates: promotion, sweep and transfer stay on `STRATEGIES`.
A file that names its rules in no `EPONYMOUS` is not read here: its rules are not in the book
until it does, and the ladder refuses it loudly, by name, where it lists the eponymous rules.
"""

from __future__ import annotations

import ast
import hashlib
import importlib
import json
import time
import tomllib
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from fnmatch import fnmatch
from functools import partial
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any
from weakref import WeakValueDictionary

import desk
from desk.store import Bar
from desk.strategy import STRATEGIES, VARIANTS, Rule, Timeframe
from lab import presets, universe, variants
from lab.blocks import BLOCKS
from lab.spec import PLACES, Ranges, Spec, made

if TYPE_CHECKING:  # lab.cell imports this module: the class is named for types only
    from lab.cell import Cell

DESK = Path(desk.__file__).parent  #: the folder of eponymous files
CATALOGUE = Path(__file__).parent / "catalogue.toml"  #: the spec book
HOMES = (  #: where strategies are written (row 248)
    *("desk/strategy.py", "desk/eponymous_*.py", "desk/intraday.py", "desk/grimes.py"),
    *("lab/intraday.py", "lab/spec.py"),
)


def strays(root: Path) -> tuple[str, ...]:
    """Each rule of desk/ and lab/ written outside `HOMES`: a class with a two-input `step`."""
    return tuple(
        f"{at}:{node.name}"
        for path in sorted([*root.glob("desk/**/*.py"), *root.glob("lab/**/*.py")])
        if not any(fnmatch(at := path.relative_to(root).as_posix(), home) for home in HOMES)
        for node in ast.walk(ast.parse(path.read_text("utf-8")))  # bounded: source files are capped
        if isinstance(node, ast.ClassDef)
        for part in node.body
        if isinstance(part, ast.FunctionDef) and part.name == "step" and len(part.args.args) == 3
    )


#: The eponymous rules read once per folder per process (R-RUNGS-64: every `rule()` globbed the
#: folder, 650,000 times in EPON's pre-flight); the files are code, fixed while a process runs.
_FOLDERS: dict[Path, dict[str, type[Rule]]] = {}


def eponymous(folder: Path | None = None) -> dict[str, type[Rule]]:
    """Every rule of every eponymous file in the folder, by name, the folder read once per
    process; a name twice is refused."""
    at = folder or DESK
    if at not in _FOLDERS:
        found: dict[str, type[Rule]] = {}
        for path in sorted(at.glob("eponymous_*.py")):
            module = importlib.import_module(f"{desk.__name__}.{path.stem}")
            for name, make in getattr(module, "EPONYMOUS", {}).items():
                if name in found or name in STRATEGIES or name in VARIANTS:
                    raise ValueError(f"{module.__name__}: the rule {name!r} is named twice")
                found[name] = make
        _FOLDERS[at] = found
    return dict(_FOLDERS[at])


#: The book read once per text of the file: its rows as written, as proven specs and as the
#: classes they make, keyed by the file and its bytes' sha256, so an edited file is read again
#: and never served stale, and a rule asked twice is one class (R-RUNGS-64).
_Book = tuple[dict[str, Any], dict[str, Spec], dict[str, type[Rule]]]
_made = made  #: the one maker of a row's rule; `lab.ladder_epon` reads it here
_SPEC_BOOKS: dict[tuple[Path, str], _Book] = {}


#: each book's files' sizes and modified times when last read, and what it made, so an unmoved
#: book is not read again; a file younger than `cell.RACY_NS` may change within its clock's tick
_STAMPED: dict[Path, tuple[tuple[tuple[Path, int, int], ...], _Book]] = {}


def _files(path: Path) -> list[Path]:
    """The book's files: the file itself, then every file of the folder of its name beside it
    (`catalogue/` beside `catalogue.toml`), in name order."""
    folder = path.with_suffix("")
    return [path, *sorted(folder.iterdir() if folder.is_dir() else [])]


def _table(files: list[Path], texts: list[bytes]) -> dict[str, Any]:
    """The rows of every file together; a row named in two files is refused by name."""
    table: dict[str, Any] = {}
    for file, text in zip(files, texts, strict=True):
        for name, row_ in tomllib.loads(text.decode("utf-8")).items():
            if name in table:
                raise ValueError(f"catalogue row {name!r} is named twice (again in {file.name})")
            table[name] = row_
    return table


def _read(book: Path | None) -> _Book:
    """The catalogue's rows by name as written, each parsed (`Spec.parse` proves its known
    answers) and the class each makes, its bytes read again only when a file's size or modified
    time moves, and its rows again only when the bytes do (S1)."""
    racy = importlib.import_module("lab.cell").RACY_NS  # lab.cell imports this module

    path = book or CATALOGUE
    files = _files(path)
    stats = [f.stat() for f in files]
    stamp = tuple((f, s.st_size, s.st_mtime_ns) for f, s in zip(files, stats, strict=True))
    if (seen := _STAMPED.get(path)) is not None and seen[0] == stamp:
        return seen[1]
    texts = [f.read_bytes() for f in files]  # bounded: the spec book, files of the code
    digest = hashlib.sha256(
        b"\0".join(f.name.encode() + b"\0" + t for f, t in zip(files, texts, strict=True))
    )
    at = (path, digest.hexdigest())
    if at not in _SPEC_BOOKS:
        table = _table(files, texts)
        made = {name: Spec.parse({"name": name, **r}) for name, r in table.items()}
        _SPEC_BOOKS[at] = (table, made, {name: _made(s) for name, s in made.items()})
    if time.time_ns() - max(s.st_mtime_ns for s in stats) > racy:
        _STAMPED[path] = (stamp, _SPEC_BOOKS[at])
    return _SPEC_BOOKS[at]


def specs(book: Path | None = None, folder: Path | None = None) -> dict[str, Spec]:
    """Every rule the catalogue names, as a parsed spec (each proven on its own known answers
    by `Spec.parse`); a row needs no Python file. `folder` is kept for the ladder's callers."""
    del folder
    return dict(_read(book)[1])


def row(name: str, book: Path | None = None) -> bytes:
    """The catalogue row a rule of that name is made from (a variant's, `row[settings]`, its
    row's), as canonical text for a key; a name with no row is refused."""
    table = _read(book)[0]
    if (base := name.partition("[")[0]) not in table:
        raise ValueError(f"no catalogue row is called {base!r}")
    return json.dumps(table[base], sort_keys=True, default=str).encode()


def rules(folder: Path | None = None) -> dict[str, type[Rule]]:
    """The desk's five, their variants, the eponymous rules, then each catalogue row with no
    Python rule, made from its spec."""
    python = {**STRATEGIES, **VARIANTS, **eponymous(folder)}
    return {**{n: c for n, c in _read(None)[2].items() if n not in python}, **python}


def rule(name: str, folder: Path | None = None) -> type[Rule]:
    """The class of the rule of that name; a variant of a row (`row[settings]`) the book lacks
    is made again from its row, kept out of `rules()`; any other name is refused."""
    book = rules(folder)
    if name not in book and "[" in name:
        return _last(_read(None)[2], name)
    if name not in book:
        raise ValueError(f"no strategy is called {name!r}")
    return book[name]


#: The variants made, held only while someone holds the class (a cell's peak stays flat however
#: many run, O360), and the book's classes they were made under (an edited book is a new dict,
#: so they are made again).
_MADE: WeakValueDictionary[str, type[Rule]] = WeakValueDictionary()
_UNDER: list[dict[str, type[Rule]]] = []


def _last(under: dict[str, type[Rule]], name: str) -> type[Rule]:
    """The variant of that name, one class while it is held and asked again (R-RUNGS-64). A
    variant is made from the catalogue alone (`folder` reaches only the eponymous files), so the
    catalogue's classes are its whole freshness token and its name its whole key."""
    if not _UNDER or _UNDER[0] is not under:
        _MADE.clear()
        _UNDER[:] = [under]
    if (kept := _MADE.get(name)) is None:
        kept = _MADE[name] = _variant(name)
    return kept


_CENT = Decimal("0.0001")


def _step(value: int | Decimal, num: int, den: int) -> int | Decimal:
    """The value times num/den: whole numbers rounded half up, decimals to four places."""
    scaled = Decimal(value) * num / den
    if isinstance(value, int):
        return int(scaled.quantize(1, rounding=ROUND_HALF_UP))
    return scaled.quantize(_CENT, rounding=ROUND_HALF_UP)


def ranges(spec: Spec) -> Ranges:
    """The row's settings at their published value and a step either side, lowest first."""
    made: dict[tuple[str, str], tuple[int | Decimal, ...]] = {}
    for place in PLACES:
        for param, value in spec.params[place].items():
            held = BLOCKS[getattr(spec, place)].params[param]
            around = (_step(value, 2, 3), value, _step(value, 3, 2))
            kept = sorted({min(max(v, held.low), held.high) for v in around})
            if len(kept) >= 3:
                made[(place, param)] = tuple(kept)
    return made


def _variant(name: str) -> type[Rule]:
    """A variant of a row, by the row's own ranges, else the chain's (a step either side); a name
    ending `|block` is that variant with his stop's block (`presets.STOP_BLOCKS`) as its stop."""
    book = specs()
    base, _, block = name.partition("|")
    try:
        spec = variants.find(book, base)
    except ValueError:
        row = book.get(base.partition("[")[0])
        if row is None:
            raise
        spec = variants.find({row.name: replace(row, ranges=ranges(row))}, base)
    if block:
        place = {name: params for name, params in presets.STOP_BLOCKS.values()}
        if block not in place:
            raise ValueError(f"no stop is called {block!r}")
        params = MappingProxyType({**spec.params, "stop": place[block]})
        spec = replace(spec, name=name, stop=block, params=params)
    return made(spec)


def daily(folder: Path | None = None) -> dict[str, type[Rule]]:
    """THE ONE DAILY DOOR: the book's rules whose declaration is a daily bar, and no other. Each
    daily job (the grid's week, `held_cells`) reads the book through it, so a rule on 5-minute
    bars never reaches one."""
    return {n: r for n, r in rules(folder).items() if r.declared.bar is Timeframe.DAILY}


NEVER_BOUGHT = "never bought"


def buys(make: type[Rule], series: Iterable[Sequence[Bar]]) -> bool:
    """Whether the rule, fresh on each run of bars and out of the market until then, ever buys."""
    for bars in series:
        rule = make()
        if any(rule.step(bar, False) for bar in bars):
            return True
    return False


def named(names: Iterable[str], signals: Callable[[str], int]) -> dict[str, str]:
    """Each of `names` whose `signals` raises, with its error, or counts none: `NEVER_BOUGHT`."""
    from lab.batch import attempt  # the cycle: batch reads cell, which reads the book

    got = ((name, attempt(partial(signals, name))) for name in names)
    return {
        name: f"{type(said).__name__}: {said}" if isinstance(said, Exception) else NEVER_BOUGHT
        for name, said in got
        if isinstance(said, Exception) or said == 0
    }


def silent(bars: Sequence[Bar], book: dict[str, type[Rule]]) -> dict[str, str]:
    """The rules of `book` that crash or never buy on `bars`, each with why (STR-08)."""
    return named(book, lambda name: buys(book[name], (bars,)))


def held_cells(start: date, end: date, folder: Path | None = None) -> tuple[Cell, ...]:
    """Each of his held lines (`universe.WATCHLIST`) by every daily rule of the book that the
    register can name (the five, eponymous and catalogue rows; desk VARIANTS wait, for
    `trials.rule_hash` finds no class `Variant`), over one window. Enter their `trials.name`s
    in the register before any is run (B6)."""
    from lab.cell import Cell  # the cycle: cell reads the book, so it is read when asked

    return tuple(
        Cell(name, line, start, end)
        for line in universe.WATCHLIST
        for name in daily(folder)
        if name not in VARIANTS
    )
