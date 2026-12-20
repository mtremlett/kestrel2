"""judge_rung_command - the command rung of the new ladder (root-blocker row 272), the one home
of the command's two questions of every line: is it one unit, and is its history there on traded
prices.
A market with a line either refuses is refused by this rung, asked of the market as planted; the
judge hands every other rung the market with those lines left out. Its column is frozen in
`placed()`."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np

from lab import judge_inputs
from lab.judge_holdings import Holdings
from lab.judge_rung import Answer, Placed, Rung
from lab.worlds import BROKEN, FALSE, HISTORY, MENDED, YEAR, World

OWNED = (
    "pence",
    "young",
    "missing",
    "adjusted",
)  #: the markets a line of which the command refuses
READER: Callable[..., judge_inputs.Refusal | None] = judge_inputs.refusal  #: the units reader
FIRST_JUDGED = f"s{YEAR + 1:05d}"  #: a year of sessions before it, though a market lacks its first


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
    """The lines either question refuses, by their place in the market."""
    left = read_units(world).left + read_histories(world).left
    return {int(x.line.split("-")[1]) for x in left}


def commands(world: World, marks: dict[str, float]) -> bool:
    """Passes only when no more lines than the mark are refused by the command's two questions."""
    return len(left_out(world)) <= marks["refused"]


def holdings(h: Holdings, marks: dict[str, float]) -> bool:
    """This rung asked of a strategy's closes, each line on traded prices: a close of nothing is a
    session the line lacks."""
    prices = np.where(h.closes > 0, h.closes, np.nan).T.astype(np.float64)
    blank = np.zeros_like(prices)
    return commands(World(blank, blank[0], (), prices), marks)


COMMAND = Rung("command", (("refused", 0.0),), commands)


def placed() -> Placed:
    """This rung, its place (after the rest: it reads lines, not a book), its frozen
    answers on every planted market and the markets it owns."""
    worlds = (
        "edge-1.0",
        "edge-0.7",
        "edge-0.4",
        "none",
        "ride",
        *BROKEN,
        *HISTORY,
        *MENDED,
        *FALSE,
    )
    answers = {w: Answer(w not in OWNED, 1.0, 5) for w in worlds}
    return Placed(6, COMMAND, answers, {w: "command" for w in OWNED})
