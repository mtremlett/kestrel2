"""judge_rung - the new ladder's rung types and the one registry that asks each rung file in its
place: a rung lives in a `lab/judge_rung_<name>.py` that gives `PLACED`, and the judge and the board
read every such file, so a new rung is a new file and no older file changes."""

from __future__ import annotations

import importlib
import pkgutil
from collections.abc import Callable, Iterable, Mapping
from types import ModuleType
from typing import NamedTuple

from lab.worlds import Plant, World

BOOK_PENCE = 10**8  #: the account in pence


class Answer(NamedTuple):
    """A rung must pass (or refuse) a planted market on `rate` of `markets` seeds."""

    passes: bool
    rate: float
    markets: int


class Rung(NamedTuple):
    """A rung: its name, its marks and what it says of a market (True: passes it)."""

    name: str
    marks: tuple[tuple[str, float], ...]
    judge: Callable[[World, dict[str, float]], bool]
    asked: Mapping[str, Plant | Callable[[int], World]] | None = None
    #: the markets it is asked (a plant, or its own maker of a seed's market); none: every plant


Column = tuple[tuple[tuple[str, float], ...], dict[str, Answer]]  #: frozen marks, each answer


class Placed(NamedTuple):
    """A rung file's gift: its place, the rung, its frozen answers and the markets it owns."""

    place: int
    rung: Rung
    answers: dict[str, Answer]
    owns: dict[str, str]  #: each market only this rung must refuse -> its name
    weak: str = ""  #: the words its row adds when the rung is weak


class Sided(NamedTuple):
    """A rung file's gift when its rung is read apart from the board: its name, its column, the
    markets only it must refuse."""

    name: str
    column: Column
    owns: dict[str, str]


def modules(package: str = "lab") -> list[ModuleType]:
    """Every `judge_rung_*` module of the package."""
    found = importlib.import_module(package)
    names = sorted(m.name for m in pkgutil.iter_modules(found.__path__))
    return [importlib.import_module(f"{package}.{n}") for n in names if n.startswith("judge_rung_")]


def discover(package: str = "lab") -> tuple[Placed, ...]:
    """Every rung file's `placed()`, in the place each gives itself."""
    return ordered(m.placed() for m in modules(package) if hasattr(m, "placed"))


def sides(package: str = "lab") -> tuple[Sided, ...]:
    """Every rung file's `sided()`: rungs the board does not ask, with their column and owners."""
    return tuple(m.sided() for m in modules(package) if hasattr(m, "sided"))


def mender(package: str = "lab") -> Callable[[World], World]:
    """The one rung file's `mend`: the market as every rung is handed it. None, or two, is a fault
    named."""
    found = [m for m in modules(package) if hasattr(m, "mend")]
    if len(found) != 1:
        raise ValueError(f"one rung file must mend a market, not {[m.__name__ for m in found]}")
    mend: Callable[[World], World] = found[0].mend
    return mend


def probes(package: str = "lab") -> dict[str, Plant]:
    """Every rung file's `BOARD_ROW`: a planted market the board shows a strategy on."""
    return dict(m.BOARD_ROW for m in modules(package) if hasattr(m, "BOARD_ROW"))


def planted(package: str = "lab") -> dict[str, Plant]:
    """Every rung file's `plants()`: the planted markets a rung keeps in its own file."""
    files = [m for m in modules(package) if hasattr(m, "plants")]
    return {w: p for m in files for w, p in m.plants().items()}


def ordered(placed: Iterable[Placed]) -> tuple[Placed, ...]:
    """The rungs in their places; two in one place is a fault, named."""
    got = tuple(sorted(placed, key=lambda p: p.place))
    places = [p.place for p in got]
    if len(set(places)) != len(places):
        raise ValueError(f"two rung files share a place: {[p.rung.name for p in got]}")
    return got


def columns(placed: Iterable[Placed]) -> dict[str, Column]:
    """Each rung's column: its marks and its frozen answers."""
    return {p.rung.name: (p.rung.marks, p.answers) for p in placed}


def owners(placed: Iterable[Placed]) -> dict[str, str]:
    """Every market a rung file owns, with that rung."""
    return {w: n for p in placed for w, n in p.owns.items()}
