"""judge - THE NEW LADDER'S DOOR, `python -m lab.judge`: a table, a row a planted market, a column
a rung, says what each rung must answer; a column is filled, its marks frozen, before its rung is
written. No real prices start while an answer is empty or wrong."""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import replace
from typing import NamedTuple

import numpy as np

from lab import judge_book, judge_costs, judge_inputs
from lab.worlds import BROKEN, FALSE, HISTORY, MENDED, YEAR, Plant, World, make

PLANTED = {f"edge-{e}": Plant(e) for e in (1.0, 0.7, 0.4)}  #: and none, and only the ride
PLANTED |= {"none": Plant(None), "ride": Plant(None, ride=True)}
PLANTED |= {
    f: Plant(None, fault=f) for f in BROKEN + HISTORY + MENDED + FALSE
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
    asked: dict[str, Plant] | None = None  #: the markets it is asked, none given: every planted one


Column = tuple[tuple[tuple[str, float], ...], dict[str, Answer]]  #: frozen marks, each answer


def must_pass(rung: str, world: str) -> bool:
    """A rung passes every planted market but the one it owns, which it alone must refuse."""
    return OWNER.get(world) != rung


def faults(rung: Rung, col: Column | None) -> list[str]:
    """Why a rung's column is not right: empty, marks moved, a world unanswered or wrong."""
    if col is None or not col[1]:
        return [f"{rung.name}: column empty"]
    out = [f"{rung.name}: marks moved from {col[0]}"] * (rung.marks != col[0])
    for world, plant in (rung.asked or PLANTED).items():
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
        ok = sum(
            rung.judge(market(s, plant), dict(rung.marks)) == a.passes for s in range(a.markets)
        )
        if ok / a.markets < a.rate:
            out.append(f"{rung.name}: {world} must {'pass' if a.passes else 'refuse'} {a.rate}")
    return out


def go(rungs: tuple[Rung, ...], table: dict[str, Column], real: Callable[[], object]) -> object:
    """Start a set of real prices only with every planted answer right; else name each fault."""
    found = [f for r in rungs for f in faults(r, table.get(r.name))] + ["no rung"] * (not rungs)
    if found:
        raise ValueError("door shut: " + "; ".join(found))  #: each fault names rung and market
    return real()


READER: Callable[..., judge_inputs.Refusal | None] = judge_inputs.refusal  #: the units reader


def read_units(world: World) -> judge_inputs.Reading:
    """The command's first question, of every line: is it one unit? A refused line is named with
    its day and both prices, and the other lines go on."""
    days = [f"s{t:05d}" for t in range(world.prices.shape[1])]
    fit: list[str] = []
    left: list[judge_inputs.Left] = []
    for i, closes in enumerate(world.prices):
        on_record = {days[t]: n for line, t, n in world.splits if line == i}
        got = READER(days, closes.tolist(), on_record)
        if got is None:
            fit.append(f"line-{i}")
        else:
            left.append(judge_inputs.Left(f"line-{i}", str(got)))
    return judge_inputs.Reading(tuple(fit), tuple(left))


FIRST_JUDGED = f"s{YEAR + 1:05d}"  #: a year of sessions before it, though a market lacks its first


def read_histories(world: World) -> judge_inputs.Reading:
    """The command's second question, of every line: is its history there, on traded prices? A line
    too young, holed or adjusted is named and counted, never a fault; the others go on."""
    held = ~np.isnan(world.prices)
    sessions = [f"s{t:05d}" for t in np.flatnonzero(held.any(axis=0))]
    lines = {
        f"line-{i}": (
            judge_inputs.Basis.ADJUSTED if i in world.adjusted else judge_inputs.Basis.TRADED,
            [f"s{t:05d}" for t in np.flatnonzero(row)],
        )
        for i, row in enumerate(held)
    }
    return judge_inputs.read_lines(lines, sessions, FIRST_JUDGED, judge_inputs.Basis.TRADED)


def market(seed: int, plant: Plant) -> World:
    """A planted market as the command hands it to a rung: each line the units or the histories
    reader refuses is left out, and the other lines go on; a split on record is mended in the days
    before it."""
    return mend(make(seed, plant))


def mend(world: World) -> World:
    """A market, planted or real, as a rung is handed it: the readers' refusals left out."""
    left = read_units(world).left + read_histories(world).left
    out = {int(x.line.split("-")[1]) for x in left}
    keep = [i for i in range(world.prices.shape[0]) if i not in out]
    prices = world.prices.copy()
    for line, t, n in world.splits:  #: a recorded split mends the days before it
        prices[line, :t] /= n
    return replace(world, returns=world.returns[keep], prices=prices[keep])


def standing(rungs: tuple[Rung, ...], table: dict[str, Column]) -> tuple[Rung, ...]:
    """The rungs whose answers are all right: the ones that stand and may judge a strategy."""
    return tuple(r for r in rungs if not faults(r, table.get(r.name)))


def show(
    name: str, rungs: tuple[Rung, ...], table: dict[str, Column], run: Callable[[Rung], bool]
) -> str:
    """A strategy's row: each rung whose answers are all right, its answer and reason (its marks)
    as the rung itself gave it; the rest counted. A pass is read only with no rung to come."""
    return row(name, rungs, standing(rungs, table), run)


def row(
    name: str, rungs: tuple[Rung, ...], up: tuple[Rung, ...], run: Callable[[Rung], bool]
) -> str:
    """A strategy's row from the rungs already found standing, so a board checks them once."""
    open_ = [(r, run(r)) for r in up]
    cells = "; ".join(
        f"{r.name} {'yes' if got else 'no'} ({', '.join(f'{k} {v}' for k, v in r.marks)})"
        for r, got in open_
    )
    to_come = len((set(OWNER.values()) | {r.name for r in rungs}) - {r.name for r, _ in open_})
    done = (
        "passes every rung"
        if open_ and to_come == 0 and all(got for _, got in open_)
        else "no verdict yet"
    )
    return f"{name}: {cells}; {to_come} rungs still to come; {done}"


OWNER = {"none": "chance", "ride": "market", "pence": "command", "fall": "stress", "died": "alive"}
OWNER |= dict(young="command", missing="command", adjusted="command")
OWNER |= dict(short="span", late="span", holed="span")
OWNER |= dict(dead="years", early="walk", copies="luck", rare="survival")
OWNER |= {"costs-1.5": "costs"}  #: an edge of one and a half times its costs, thinner than twice
#: the one rung that must refuse each planted market (a pence line: the command, before any rung)
Board = dict[str, dict[str, tuple[int, int]]]  #: rung -> market -> (seeds right, seeds tried)


def board(rungs: tuple[Rung, ...], seeds: int = 3) -> Board:
    """Each rung on each planted market: right when it refuses a market it owns, passes the rest.
    A market refused by a rung that does not own it is wrong, whatever the reason."""
    return {
        r.name: {
            w: (
                sum(
                    r.judge(market(s, p), dict(r.marks)) == must_pass(r.name, w)
                    for s in range(seeds)
                ),
                seeds,
            )
            for w, p in (r.asked or PLANTED).items()
        }
        for r in rungs
    }


def render(table: Board) -> str:
    """The board as text: a row a rung, each market's right of how many."""
    return chr(10).join(
        f"{rung}: " + ", ".join(f"{w} {right}/{of}" for w, (right, of) in row.items())
        for rung, row in table.items()
    )


CAPITAL, PROBE = 10**8, 10  #: the account in pence, and the tenth of a day's share the probe holds
COSTED = {"costs-3": Plant(4.4), "costs-1.5": Plant(2.2)}  #: edges that are 3 and 1.5 times costs


def paid(world: World) -> judge_costs.Read:
    """The probe: a tenth of an equal share in each line that rose today, held tomorrow, as a book
    at the desk's one schedule of costs and again at twice every one (a tenth, so the account's own
    growth does not bend the straight line through the two)."""
    closes = np.round(world.prices.T * 100).astype(np.int64)
    rose = np.zeros(closes.shape, dtype=np.bool_)
    rose[1:] = closes[1:] > closes[:-1]
    weights = judge_book.take(rose, closes.shape[1]) // PROBE
    return judge_costs.read(closes, weights, CAPITAL, judge_book.Costs())


def spares(world: World, marks: dict[str, float]) -> bool:
    """Passes only a mean daily gain above the floor (nothing) with every cost doubled; the times
    costs could rise is `paid(world).times`, shown beside it."""
    return paid(world).doubled > marks["floor"]


COSTS = Rung("costs", (("floor", 0.0),), spares, COSTED)

WRITTEN: tuple[Rung, ...] = (COSTS,)  #: the rungs written so far, each added with its column below
DOOR_COLUMNS: dict[str, Column] = {  #: each rung's column, filled before the rung is written
    "costs": (
        COSTS.marks,
        {"costs-3": Answer(True, 0.97, 200), "costs-1.5": Answer(False, 0.97, 200)},
    )
}


def planted_costs_3(rung: Rung) -> bool:
    """The board's one strategy so far: a planted edge of three times its costs, asked of a rung."""
    return rung.judge(market(0, COSTED["costs-3"]), dict(rung.marks))


if __name__ == "__main__":  #: the board first, so a broken rung shows; exits 1 on any fault
    sys.stdout.write(render(board(WRITTEN)) + chr(10))
    sys.stdout.write(show("planted-costs-3", WRITTEN, DOOR_COLUMNS, planted_costs_3) + chr(10))
    go(
        WRITTEN,
        DOOR_COLUMNS,
        lambda: sys.stdout.write(f"door open: {len(WRITTEN)} rungs" + chr(10)),
    )
