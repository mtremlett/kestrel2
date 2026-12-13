"""judge_board - A STRATEGY'S SETTINGS AND MARKS, DATED BEFORE IT IS FIRST JUDGED, AND ITS ROW.

The board's prices are read through the ladder's one price door (`history_bars.reader`), nowhere
else, and each row carries the day it was judged. Each strategy on the board files its settings
and every rung's marks with the day they were written.
A file dated on or after the strategy's first run, or none at all, is refused by its name,
so a setting changed after a run cannot go unseen."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date
from functools import partial
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from desk.lines import Line
from desk.store import Bar
from lab import judge, judge_book, judge_costs
from lab.judge_strategies import THE_FOUR, held
from lab.worlds import World


class Filed(NamedTuple):
    """One strategy's file: its settings and each rung's marks, with the day they were written."""

    strategy: str
    written: date
    settings: tuple[tuple[str, float], ...]
    marks: tuple[tuple[str, tuple[tuple[str, float], ...]], ...]  #: rung -> its marks


class Refused(ValueError):
    """A strategy whose file is missing, or dated no earlier than its first run."""


def accept(files: dict[str, Filed], first_runs: dict[str, date]) -> dict[str, Filed]:
    """The files of every strategy that has run, each dated before its first run, else refused."""
    for name, ran in sorted(first_runs.items()):
        filed = files.get(name)
        if filed is None:
            raise Refused(f"{name}: no settings or marks on file before its first run, {ran}")
        if filed.written >= ran:
            raise Refused(f"{name}: file dated {filed.written}, not before its first run, {ran}")
    return files


class Cell(NamedTuple):
    """One rung's answer for one strategy, with the day it was judged."""

    answer: bool
    judged: date


Kept = dict[str, dict[str, Cell]]  #: strategy -> rung -> its answer, kept from run to run


def extend(
    kept: Kept,
    up: tuple[judge.Rung, ...],
    ask: Callable[[str, judge.Rung], bool],
    judged: date,
) -> Kept:
    """The kept board with a column for each standing rung it lacks, asked now and dated `judged`;
    a column already kept is never asked again, its answer and day unchanged."""
    return {
        name: {r.name: kept.get(name, {}).get(r.name) or Cell(ask(name, r), judged) for r in up}
        for name in THE_FOUR
    }


def real_world(door: Callable[[Line], Sequence[Bar]], lines: Sequence[Line]) -> World:
    """The lines' closes, each read once through the price door, as a market a rung is judged on:
    a session a line lacks is left empty, never filled."""
    bars = [{b.day: float(b.close) for b in door(line)} for line in lines]
    sessions = sorted(set().union(*bars))
    prices = np.array([[held.get(day, np.nan) for day in sessions] for held in bars])
    moves = np.zeros_like(prices)
    moves[:, 1:] = np.diff(np.log(prices), axis=1)
    return World(moves, np.full(len(sessions), np.nanstd(moves)), (), prices)


def rows(
    door: Callable[[Line], Sequence[Bar]], lines: Sequence[Line], judged: date
) -> tuple[str, ...]:
    """Each strategy's row on the real prices: every rung that stands, its answer, and the day.

    `lines` are the ten kinds' lines, cash last; a line the readers leave out, or a session any
    lacks, is refused by name, for a strategy holds every kind."""
    world = judge.mend(real_world(door, lines))
    if world.prices.shape[0] != len(lines) or np.isnan(world.prices).any():
        raise ValueError(f"the board needs all {len(lines)} lines whole on one set of sessions")
    closes = np.round(world.prices.T * 100).astype(np.int64)
    up = judge.standing(judge.WRITTEN, judge.DOOR_COLUMNS)
    kept = extend({}, up, partial(_asked, closes=closes), judged)
    return tuple(
        judge.row(name, judge.WRITTEN, up, partial(_kept_answer, cells=kept[name]))
        + f"; judged {judged}"
        for name in THE_FOUR
    )


def _kept_answer(rung: judge.Rung, cells: dict[str, Cell]) -> bool:
    """A rung's kept answer in one strategy's row."""
    return cells[rung.name].answer


def _asked(name: str, rung: judge.Rung, closes: NDArray[np.int64]) -> bool:
    """One rung's answer for one strategy's own holdings; a rung the board cannot yet ask of a
    strategy is refused, never answered for it."""
    if rung.name != "costs":
        raise NotImplementedError(f"{rung.name}: not yet asked of a strategy's holdings")
    read = judge_costs.read(closes, held(name, closes), judge.CAPITAL, judge_book.Costs())
    return read.doubled > dict(rung.marks)["floor"]
