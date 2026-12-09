"""rulebook - THE LAB'S ONE LIST OF RULES BY NAME: the desk's five (`desk.strategy.STRATEGIES`),
their variants (`desk.strategy.VARIANTS`) and every rule of every `desk/eponymous_*.py`,
found by the folder, each file naming its rules in an `EPONYMOUS` mapping of name to class.

Only the five are the A-GATE's candidates: promotion, sweep and transfer stay on `STRATEGIES`.
A file that names its rules in no `EPONYMOUS` is not read here: its rules are not in the book
until it does, and the ladder refuses it loudly, by name, where it lists the eponymous rules.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import time
import tomllib
from dataclasses import replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import TYPE_CHECKING, Any

import desk
from desk.strategy import STRATEGIES, VARIANTS, Rule, Timeframe
from lab import universe, variants
from lab.blocks import BLOCKS
from lab.spec import PLACES, Ranges, Spec, SpecRule

if TYPE_CHECKING:  # lab.cell imports this module: the class is named for types only
    from lab.cell import Cell

DESK = Path(desk.__file__).parent  #: the folder of eponymous files
CATALOGUE = Path(__file__).parent / "catalogue.toml"  #: the spec book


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
_SPEC_BOOKS: dict[tuple[Path, str], _Book] = {}
#: Each file's size and modified time as last hashed, with the key it hashed to: a file whose
#: stamp has not moved is not read again (as `cell._read`), and a made variant is kept beside
#: its row's classes under the same key.
_STAMPS: dict[Path, tuple[tuple[int, int], tuple[Path, str]]] = {}
_VARIANTS: dict[tuple[Path, str], dict[str, type[Rule]]] = {}


def _key(path: Path) -> tuple[Path, str]:
    """The book's key: its bytes are hashed only when its size or modified time moves; a file
    younger than `cell.RACY_NS` is read each time, an edit inside one clock tick keeping both."""
    from lab.cell import RACY_NS  # the cycle: cell reads the book, so it is read when asked

    stat = path.stat()
    stamp = (stat.st_size, stat.st_mtime_ns)
    if (seen := _STAMPS.get(path)) is not None and seen[0] == stamp:
        return seen[1]
    text = path.read_bytes()  # bounded: the spec book, one file of the code
    key = (path, hashlib.sha256(text).hexdigest())
    if key not in _SPEC_BOOKS:
        table = tomllib.loads(text.decode("utf-8"))
        made = {name: Spec.parse({"name": name, **r}) for name, r in table.items()}
        _SPEC_BOOKS[key] = (table, made, {name: _made(s) for name, s in made.items()})
    if time.time_ns() - stat.st_mtime_ns > RACY_NS:
        _STAMPS[path] = (stamp, key)
    return key


def _read(book: Path | None) -> _Book:
    """The catalogue's rows by name as written, each parsed (`Spec.parse` proves its known
    answers) and the class each makes, read again only when the file's bytes change (S1)."""
    return _SPEC_BOOKS[_key(book or CATALOGUE)]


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


def _made(spec: Spec) -> type[Rule]:
    """The rule a spec makes with no arguments, `SpecRule` by module and name (as a variant's)."""
    return type(
        "SpecRule",
        (SpecRule,),
        {"__init__": lambda self: SpecRule.__init__(self, spec), "__module__": SpecRule.__module__},
    )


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
        return _variant(name, folder)
    if name not in book:
        raise ValueError(f"no strategy is called {name!r}")
    return book[name]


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


def _variant(name: str, folder: Path | None) -> type[Rule]:
    """A variant of a row, by the row's own ranges, else the chain's (a step either side)."""
    key = _key(CATALOGUE)
    kept = _VARIANTS.setdefault(key, {})
    if name not in kept:
        kept[name] = _made_variant(specs(folder=folder), name)
    return kept[name]


def _made_variant(book: dict[str, Spec], name: str) -> type[Rule]:
    """The variant's class, made from the book's ranges for its row, else the chain's."""
    try:
        return variants.rule(book, name)
    except ValueError:
        row = book.get(name.partition("[")[0])
        if row is None:
            raise
        return variants.rule({row.name: replace(row, ranges=ranges(row))}, name)


def daily(folder: Path | None = None) -> dict[str, type[Rule]]:
    """THE ONE DAILY DOOR: the book's rules whose declaration is a daily bar, and no other. Each
    daily job (the grid's week, `held_cells`) reads the book through it, so a rule on 5-minute
    bars never reaches one."""
    return {n: r for n, r in rules(folder).items() if r.declared.bar is Timeframe.DAILY}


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
