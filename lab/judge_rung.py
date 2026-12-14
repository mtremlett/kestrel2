"""judge_rung - THE JUDGE FINDS ITS RUNGS BY WHAT EACH RUNG'S OWN FILE SAYS OF ITSELF.

A rung stands in a file named `lab/judge_rung_<name>.py` whose `says()` gives its place in the
order, the rung itself with its marks and planted markets, its column of frozen answers and the
planted markets it alone must refuse. Adding a rung is adding a file:
no older file changes. Two files that claim one place are a fault, named."""

from __future__ import annotations

import hashlib
import importlib
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from lab.worlds import Plant, World

ACCOUNT_PENCE = 10**8  #: the account every rung's book is given, in pence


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
    asked: dict[str, Plant] | None = None  #: the markets it is asked, none given: every planted one


Column = tuple[tuple[tuple[str, float], ...], dict[str, Answer]]  #: frozen marks, each answer


class Said(NamedTuple):
    """What a rung's file says of itself: its place, the rung, its column, the markets it owns."""

    place: int
    rung: Rung
    column: Column
    owns: dict[str, str]


class Found(NamedTuple):
    """A rung's file and what it said."""

    module: str
    said: Said


HERE = Path(__file__).parent


def find(folder: Path = HERE, package: str = "lab") -> tuple[Found, ...]:
    """Every `judge_rung_*.py` of the folder in the order each says; one place twice is refused."""
    out: dict[int, Found] = {}
    for path in sorted(folder.glob("judge_rung_*.py")):
        name = f"{package}.{path.stem}" if package else path.stem
        mod = importlib.import_module(name)
        got = Found(name, mod.says())
        place = got.said.place
        if place in out:
            raise ValueError(f"{out[place].module} and {name} both claim place {place}")
        out[place] = got
    return tuple(out[p] for p in sorted(out))


def code_of(found: tuple[Found, ...]) -> dict[str, str]:
    """The parts that name the code a rung's answers are kept under: each rung file's digest, so a
    file changed names other answers."""
    return {
        f.module: hashlib.sha256(
            Path(
                importlib.import_module(f.module).__file__ or ""
            ).read_bytes()  # bounded: one rung file
        ).hexdigest()
        for f in found
    }
