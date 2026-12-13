"""judge - THE NEW LADDER'S DOOR, `python -m lab.judge`: a table, a row a planted market, a column
a rung, says what each rung must answer; a column is filled, its marks frozen, before its rung is
written. No real prices start while an answer is empty or wrong."""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import NamedTuple

from lab.worlds import BROKEN, HISTORY, Plant, World, make

PLANTED = {f"edge-{e}": Plant(e) for e in (1.0, 0.7, 0.4)}  #: and none, and only the ride
PLANTED |= {"none": Plant(None), "ride": Plant(None, ride=True)}
PLANTED |= {
    f: Plant(None, fault=f) for f in BROKEN + HISTORY
}  #: and one fault a market, each its own row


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


def must_pass(rung: str, world: str) -> bool:
    """A rung passes every planted market but the one it owns, which it alone must refuse."""
    return OWNER.get(world) != rung


def faults(rung: Rung, col: Column | None) -> list[str]:
    """Why a rung's column is not right: empty, marks moved, a world unanswered or wrong."""
    if col is None or not col[1]:
        return [f"{rung.name}: column empty"]
    out = [f"{rung.name}: marks moved from {col[0]}"] * (rung.marks != col[0])
    for world, plant in PLANTED.items():
        a = col[1].get(world)
        if (
            a is None
            or not (0 < a.rate <= 1 and a.markets >= 3)
            or a.passes != must_pass(rung.name, world)
        ):
            out.append(
                f"{rung.name}: no usable answer for {world}"
            )  #: only its own market is refused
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


OWNER = {"none": "chance", "ride": "market", "pence": "units", "fall": "stress", "died": "alive"}
OWNER |= dict(young="age", missing="sessions", short="span", late="span", holed="span")
#: the one rung that must refuse each planted market
Board = dict[str, dict[str, tuple[int, int]]]  #: rung -> market -> (seeds right, seeds tried)


def board(rungs: tuple[Rung, ...], seeds: int = 3) -> Board:
    """Each rung on each planted market: right when it refuses a market it owns, passes the rest.
    A market refused by a rung that does not own it is wrong, whatever the reason."""
    return {
        r.name: {
            w: (
                sum(
                    r.judge(make(s, p), dict(r.marks)) == must_pass(r.name, w) for s in range(seeds)
                ),
                seeds,
            )
            for w, p in PLANTED.items()
        }
        for r in rungs
    }


def render(table: Board) -> str:
    """The board as text: a row a rung, each market's right of how many."""
    return chr(10).join(
        f"{rung}: " + ", ".join(f"{w} {right}/{of}" for w, (right, of) in row.items())
        for rung, row in table.items()
    )


WRITTEN: tuple[Rung, ...] = ()  #: the rungs written so far, each added with its column below
DOOR_COLUMNS: dict[str, Column] = {}  #: each rung's column, filled before the rung is written


if __name__ == "__main__":  #: the board first, so a broken rung shows; exits 1 on any fault
    sys.stdout.write(render(board(WRITTEN)) + chr(10))
    go(
        WRITTEN,
        DOOR_COLUMNS,
        lambda: sys.stdout.write(f"door open: {len(WRITTEN)} rungs" + chr(10)),
    )
