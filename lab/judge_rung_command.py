"""judge_rung_command - the command rung of the new ladder, and the one home of the command's two
questions of every line: is it one unit, and is its history there on traded prices.
`mend` hands every rung the market with the lines either question refuses left out, and the market
as planted rides beside it, so this rung reads what was taken out from that one place on every
path: the door's board, the final answer and the real prices alike. Its column is frozen in
`placed()`."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace

import numpy as np

from lab import judge_inputs
from lab.judge_holdings import Holdings
from lab.judge_rung import Answer, Placed, Rung
from lab.worlds import BROKEN, FALSE, HISTORY, MENDED, YEAR, World

OWNED = ("pence", "young", "missing", "adjusted")  #: the markets with a line the command refuses
READER: Callable[..., judge_inputs.Refusal | None] = judge_inputs.refusal  #: the units reader
FIRST_JUDGED = f"s{YEAR + 1:05d}"  #: a year of sessions before it, though a market lacks its first


@dataclass(frozen=True)
class Mended(World):
    """A market as a rung is handed it, with the market as planted (or as read) beside it."""

    planted: World | None = None


def as_planted(world: World) -> World:
    """The market before the command left any line out: the one a mended market carries, else
    the market itself."""
    return world.planted if isinstance(world, Mended) and world.planted is not None else world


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


def read_histories(world: World) -> judge_inputs.Reading:
    """The command's second question, of every line: is its history there, on traded prices? A line
    too young, holed or adjusted is named and counted, never a fault; the others go on."""
    held = ~np.isnan(world.prices)
    named = np.array([f"s{t:05d}" for t in range(held.shape[1])], dtype=object)  # named once
    sessions = named[held.any(axis=0)].tolist()
    lines = {
        f"line-{i}": (
            judge_inputs.Basis.ADJUSTED if i in world.adjusted else judge_inputs.Basis.TRADED,
            named[row].tolist(),
        )
        for i, row in enumerate(held)
    }
    return judge_inputs.read_lines(lines, sessions, FIRST_JUDGED, judge_inputs.Basis.TRADED)


def left_out(world: World) -> set[int]:
    """The lines of the market as planted that either question refuses, by their place."""
    planted = as_planted(world)
    left = read_units(planted).left + read_histories(planted).left
    return {int(x.line.split("-")[1]) for x in left}


def mend(world: World) -> Mended:
    """A market, planted or real, as a rung is handed it: the readers' refusals left out, a split
    on record mended in the days before it (so none is left to mend, and no adjusted line left),
    and the market as planted carried beside."""
    out = left_out(world)
    keep = [i for i in range(world.prices.shape[0]) if i not in out]
    prices = world.prices.copy()
    for line, t, n in world.splits:  #: a recorded split mends the days before it
        prices[line, :t] /= n
    kept = replace(world, returns=world.returns[keep], prices=prices[keep], splits=(), adjusted=())
    fields = {k: getattr(kept, k) for k in World.__dataclass_fields__}
    return Mended(**fields, planted=as_planted(world))


def commands(world: World, marks: dict[str, float]) -> bool:
    """Passes only when no more lines of the market as planted than the mark are refused by the
    command's two questions, however mended the market it is handed."""
    return len(left_out(world)) <= marks["refused"]


def used(h: Holdings) -> list[int]:
    """The lines a strategy's answer rests on: each it held on any day, the market (the first) and
    cash (the last). A bad line among the others is refused alone, not the strategy (RB-507)."""
    held = np.flatnonzero((h.held() > 0).any(axis=0))
    return sorted({0, h.closes.shape[1] - 1} | {int(c) for c in held})


def holdings(h: Holdings, marks: dict[str, float], paper: bool = False) -> bool:
    """This rung asked of a strategy's closes, each line on traded prices: a close of nothing is a
    session the line lacks. For a `paper` trial, only of the lines it `used`."""
    closes = h.closes[:, used(h)] if paper else h.closes
    prices = np.where(closes > 0, closes, np.nan).T.astype(np.float64)
    blank = np.zeros_like(prices)
    return commands(World(returns=blank, swing=blank[0], falls=(), prices=prices), marks)


COMMAND = Rung("command", (("refused", 0.0),), commands)


def placed() -> Placed:
    """This rung, its place (last: it reads lines, not a book), its frozen answers on every planted
    market (its own four refused, the rest passed, on five seeds of five) and the markets it
    owns."""
    worlds = ("edge-1.0", "edge-0.7", "edge-0.4", "none", "ride", *BROKEN, *HISTORY, *MENDED)
    answers = {w: Answer(w not in OWNED, 1.0, 5) for w in (*worlds, *FALSE)}
    return Placed(8, COMMAND, answers, {w: "command" for w in OWNED})
