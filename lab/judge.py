"""judge - THE NEW LADDER'S DOOR, `python -m lab.judge`: a table, a row a planted market, a column
a rung, says what each rung must answer; a column is filled, its marks frozen, before its rung is
written. No real prices start while an answer is empty or wrong."""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import NamedTuple

from lab.worlds import Plant, World, make

PLANTED = {f"edge-{e}": Plant(e) for e in (1.0, 0.7, 0.4)}  #: and none, and only the ride
PLANTED |= {"none": Plant(None), "ride": Plant(None, ride=True)}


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


Column = tuple[tuple[tuple[str, float], ...], dict[str, Answer]]  #: frozen marks, each answer


def faults(rung: Rung, col: Column | None) -> list[str]:
    """Why a rung's column is not right: empty, marks moved, a world unanswered or wrong."""
    if col is None or not col[1]:
        return [f"{rung.name}: column empty"]
    out = [f"{rung.name}: marks moved from {col[0]}"] * (rung.marks != col[0])
    for world, plant in PLANTED.items():
        a = col[1].get(world)
        if a is None or not (0 < a.rate <= 1 and a.markets >= 3) or a.passes != (world[0] == "e"):
            out.append(f"{rung.name}: no usable answer for {world}")  #: only edges may pass
            continue
        ok = sum(rung.judge(make(s, plant), dict(rung.marks)) == a.passes for s in range(a.markets))
        if ok / a.markets < a.rate:
            out.append(f"{rung.name}: {world} must {'pass' if a.passes else 'refuse'} {a.rate}")
    return out


def go(rungs: tuple[Rung, ...], table: dict[str, Column], real: Callable[[], object]) -> object:
    """Start a set of real prices only with every planted answer right; else name each fault."""
    found = [f for r in rungs for f in faults(r, table.get(r.name))] + ["no rung"] * (not rungs)
    if found:
        raise ValueError("door shut: " + "; ".join(found))  #: each fault names rung and market
    return real()


def show(
    name: str, rungs: tuple[Rung, ...], table: dict[str, Column], run: Callable[[Rung], bool]
) -> str:
    """A strategy's row: the rungs whose answers are all right, shown; the rest counted, no pass."""
    open_ = {r.name: run(r) for r in rungs if not faults(r, table.get(r.name))}
    return f"{name}: {open_}, {len(rungs) - len(open_)} rungs still to come"


WRITTEN: tuple[Rung, ...] = ()  #: the rungs written so far, each added with its column below
DOOR_COLUMNS: dict[str, Column] = {}  #: each rung's column, filled before the rung is written


if __name__ == "__main__":  #: exits 1, naming each fault, while an answer is empty or wrong
    go(WRITTEN, DOOR_COLUMNS, lambda: sys.stdout.write(f"door open: {len(WRITTEN)} rungs\n"))
