"""judge_board - A STRATEGY'S SETTINGS AND MARKS, DATED BEFORE IT IS FIRST JUDGED, AND ITS ROW.

The board's prices are read through the ladder's one price door (`history_bars.reader`), nowhere
else, and each row carries the day it was judged. Each strategy on the board files its settings
and every rung's marks with the day they were written.
A file dated on or after the strategy's first run, or none at all, is refused by its name,
so a setting changed after a run cannot go unseen."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Sequence
from datetime import date
from functools import partial
from pathlib import Path
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from desk.lines import Line
from desk.store import Bar
from lab import history_bars, judge, judge_book, judge_costs, judge_strategies, universe
from lab.judge_strategies import THE_FOUR, held
from lab.universe_parts import BROAD
from lab.worlds import YEAR, World

FILED = date(2026, 12, 13)  #: the day the settings and marks were filed, as on main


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
        + _figures(judge_costs.read(closes, held(name, closes), judge.CAPITAL, judge_book.Costs()))
        + f"; judged {judged}"
        for name in THE_FOUR
    )


def _figures(read: judge_costs.Read) -> str:
    """A row's money: the yearly gain after costs, with every cost doubled, and how many times the
    costs could rise before the gain is gone."""
    year = YEAR / judge.CAPITAL
    return (
        f"; yearly gain {read.gain * year:.2%}, doubled costs {read.doubled * year:.2%},"
        f" costs could rise {read.times:.1f} times"
    )


def filed() -> dict[str, Filed]:
    """Each strategy's settings and the rungs' marks as filed on `FILED`."""
    settings = tuple((f"blend {lag}", float(lag)) for lag in judge_strategies.BLEND)
    settings += (
        ("dual", float(judge_strategies.DUAL)),
        ("average", float(judge_strategies.AVERAGE)),
    )
    settings += tuple((f"rank {lag}", float(lag)) for lag in judge_strategies.RANK)
    marks = tuple((r.name, r.marks) for r in judge.WRITTEN)
    return {name: Filed(name, FILED, settings, marks) for name in THE_FOUR}


def funds() -> tuple[Line, ...]:
    """The ten broad kinds' United States funds, cash last; a fund the lists lack is refused."""
    listed = {ln.symbol: ln for ln in universe.UNIVERSE if ln.venue == "US"}
    missing = [f"{kind} ({us})" for kind, (us, _) in BROAD.items() if us not in listed]
    if missing:
        raise Refused(f"no fund listed for {', '.join(missing)}")
    return tuple(listed[us] for us, _ in BROAD.values())


def command(
    door: Callable[[Line], Sequence[Bar]], judged: date, lines: Sequence[Line] | None = None
) -> tuple[str, ...]:
    """The four strategies' rows on the funds' real prices, from the last fund's first day. Refused
    by name, with no row, when a file is not dated before `judged`, a fund is not held, or a fund
    lacks a session another has."""
    accept(filed(), {name: judged for name in THE_FOUR})
    lines = lines or funds()
    held_: dict[str, list[Bar]] = {}
    for ln in lines:
        try:
            held_[ln.symbol] = list(door(ln))
        except ValueError as why:  #: the door's own refusal of a fund it does not hold
            raise Refused(f"not held: {ln.symbol}: {why}") from why
    empty = [s for s, b in held_.items() if not b]
    if empty:
        raise Refused(f"not held: {', '.join(empty)}")
    start = max(b[0].day for b in held_.values())
    whole = {s: [b for b in got if b.day >= start] for s, got in held_.items()}
    sessions = set().union(*({b.day for b in got} for got in whole.values()))
    for symbol, got in whole.items():
        lacks = sorted(sessions - {b.day for b in got})
        if lacks:
            raise Refused(f"{symbol}: lacks {len(lacks)} sessions, the first {lacks[0]}")
    try:
        return rows(lambda ln: whole[ln.symbol], lines, judged)
    except ValueError as why:  #: a fund the readers leave out, or too short a history
        raise Refused(str(why)) from why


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


if __name__ == "__main__":  #: the command: `python -m lab.judge_board`
    try:
        got = command(history_bars.reader(Path(os.environ["KESTREL2_DATA"])), date.today())
    except Refused as why:
        sys.exit(f"refused: {why}")
    sys.stdout.write(chr(10).join(got) + chr(10))
