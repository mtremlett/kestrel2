"""ladder_set_epon - SET EPON (R-RUNNER-81): every rule of every `desk/eponymous_*.py` on every
line the research store holds but the grid's (`GRID`), each line only over its member days
(`lab/ladder_survivors.py`), judged by the cell engine of `lab/ladder.py` on the pool, in its own
register and results file, its table written by `lab/ladder_table.py`, then the weather contest's
line. `epon` is the set runner every eponymous set shares, its plan named by the set.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import NamedTuple

from desk import collector
from desk.lines import Line
from lab import (
    cell,
    history_bars,
    ladder,
    ladder_pool,
    ladder_preflight,
    market,
    members,
    universe,
    weather,
)
from lab.batch import Bars
from lab.cell import Cell
from lab.ladder import FOLDER, Plan, run
from lab.ladder_epon import eponymous
from lab.ladder_survivors import survivors
from lab.ladder_table import NL, publish
from lab.rung import Rates

#: The grid's lines (#3158), held for it and never read by a set before the grid's first pass
#: (rungs-epon-lines, O291): EPON was judged ready on the lists without them.
GRID = frozenset(universe.RUSSELL)


class Store(NamedTuple):
    """What a set reads of the history database: a maker of each line's bars, the pound per
    dollar and the lines held."""

    make: Callable[[], Bars]
    pounds: dict[date, Decimal]
    held: tuple[Line, ...]


def store(home: Path) -> Store:
    """The history database as a set reads it: `history_bars.reader`'s maker, then its pounds,
    then its lines less the grid's."""
    held = tuple(line for line in history_bars.lines(home) if line not in GRID)
    return Store(partial(history_bars.reader, home), history_bars.pounds(home), held)


EPON = Plan(
    "EPON", "set EPON: does an eponymous rule earn on a line the store holds?", "EPON", True
)


def epon(
    home: Path,
    bars: Bars,
    pounds: Rates,
    lines: Sequence[Line],
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    rules: Sequence[str] | None = None,
    go: Callable[..., str] = run,
    plan: Plan = EPON,
    records: Mapping[str, members.Record] = members.RECORDS,
) -> str:
    """A set: each rule on each line, judged and kept under the plan's own register, then its
    table written: the counts line and `SET <tag>: <n> rules, <passed> passed, table <path>`. A
    line with a hole no source holds is left out, named in the table (R-RUNNER-575)."""
    rules = eponymous() if rules is None else rules
    todo, notes = survivors(rules, lines, records)
    left = ladder_preflight.holed(todo, bars, market.named(home))
    todo, notes = (
        tuple(c for c in todo if c not in left),
        notes + tuple(dict.fromkeys(left.values())),
    )
    counts = go(home, bars, pounds, todo, now, plan)  #: a rule's lines together: its pool once
    return publish(home, bars, pounds, (todo, rules, notes), counts, plan, len(lines))


def planned(home: Path, plan: Plan, began: datetime, cells: int) -> None:
    """At a run's start, one line beside its results, `<stem>.planned.json`: its run id (the
    start), the code it judges with (`cell.LOADED`) and its cells planned, so the runner's watch
    reads cells written against cells planned (rungs-epon-planned-cells)."""
    (folder := home / FOLDER).mkdir(parents=True, exist_ok=True)
    line = {"run": began.isoformat(), "sha": cell.LOADED, "cells": cells}
    (folder / f"{plan.stem}.planned.json").write_text(json.dumps(line) + "\n")


def pooled(make: Callable[[], Bars]) -> Callable[..., str]:
    """`run` on the pool, the bars made in each worker by `make`, after the same pre-flight as
    `ladder.run` (L20): a set whose bars have a gap refuses to start; a missing pound day is its
    cell's named reason, never a refused set."""

    def go(
        home: Path,
        _: object,
        pounds: Rates,
        todo: Sequence[Cell],
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        plan: Plan = ladder.FIRST,
    ) -> str:
        ladder_preflight.preflight(todo, make())
        planned(home, plan, began := now(), len(todo))  #: a refused set writes nothing
        return ladder_pool.run(home, make, pounds, todo, lambda: began, plan)  #: one run id

    return go


def weather_line(home: Path, bars: Bars, held: Sequence[Line], vix: Mapping[date, Decimal]) -> str:
    """Run the weather contest (part 1) on the US market line (`ladder.MARKETS`) with breadth
    over the held lines and macro on `vix` (VIXCLS, REG-07; none held: macro cannot score, said),
    write weather.md and .json under ladder/sets, and say it in one line. A layer that joins
    changes no verdict yet."""
    us = market.line_for(ladder.MARKETS["US"])
    entries = weather.contest(bars(us), {one.symbol: bars(one) for one in held}, vix=vix)
    (sets := home / FOLDER / "sets").mkdir(parents=True, exist_ok=True)
    weather.write(sets, entries)
    said = [
        f"{e.layer} cannot score"
        if e.contest is None
        else f"{e.layer} {'joins' if e.contest.wins else 'stays out'}, worst fold "
        f"{e.contest.layer:.6f} against trend's {e.contest.trend:.6f}"
        for e in entries
    ]
    trials_ = max((e.contest.trials for e in entries if e.contest), default=0)
    return f"weather: {'; '.join(said)}; {trials_} trials"


def judge(home: Path) -> str:
    """Set EPON on the store's bars, on the pool, then the weather contest's line, its VIXCLS as
    the collector knew it at the run's start, read first (the clock here, at the command's edge),
    so a store that cannot answer refuses the run before it begins, never after."""
    vix = dict(collector.macro(home, "VIXCLS", datetime.now(UTC)))
    make, pounds, held = store(home)
    said = epon(home, make(), pounds, held, go=pooled(make))
    return said + NL + weather_line(home, make(), held, vix)
