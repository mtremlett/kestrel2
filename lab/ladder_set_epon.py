"""ladder_set_epon - SET EPON (R-RUNNER-81): every `desk/eponymous_*.py` rule on every line
the store holds but the grid's (`GRID`), each over its member days (`lab/ladder_survivors.py`),
judged by `lab/ladder.py`'s cell engine on the pool, its table by `lab/ladder_table.py`, then the
weather contest's line; `epon` is the runner every eponymous set shares."""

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
    batch,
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
from lab.ladder_kept import Kept
from lab.ladder_survivors import survivors
from lab.ladder_table import NL, publish
from lab.rung import Rates

#: The grid's lines (#3158), held for it and never read by a set before the grid's first pass
#: (rungs-epon-lines, O291): EPON was judged ready on the lists without them.
GRID = frozenset(universe.RUSSELL)


class Store(NamedTuple):
    """What a set reads of the history database: a bars maker, pounds, the lines held."""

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
    last: Kept | None = None,
) -> str:
    """A set: each rule on each line, judged and kept under the plan's own register, then its
    table written: the counts line and `SET <tag>: <n> rules, <passed> passed, table <path>`. A
    line with a hole no source holds is left out, named in the table (R-RUNNER-575). The heartbeat
    goes on through the table's writing, naming its phase; `last` is the pass's own read."""
    rules = eponymous() if rules is None else rules
    todo, notes = survivors(rules, lines, records)
    left = ladder_preflight.holed(todo, bars, market.named(home))
    todo, notes = (
        tuple(c for c in todo if c not in left),
        notes + tuple(dict.fromkeys(left.values())),
    )
    counts = go(home, bars, pounds, todo, now, plan)  #: a rule's lines together: its pool once
    with ladder_pool.beating(home / FOLDER / f"{plan.tag}.heartbeat.json", "publishing"):
        return publish(home, bars, pounds, (todo, rules, notes), counts, plan, len(lines), last)


def planned(home: Path, plan: Plan, began: datetime, todo: Sequence[Cell]) -> None:
    """At a run's start, `<stem>.planned.json` beside the results: run id, code sha, the cells
    planned and their keys (the watch counts them; the command judges faults on them only)."""
    (folder := home / FOLDER).mkdir(parents=True, exist_ok=True)
    keys = [batch.row(c) for c in todo]
    line = {"run": began.isoformat(), "sha": cell.LOADED, "cells": len(keys), "keys": keys}
    (folder / f"{plan.stem}.planned.json").write_text(json.dumps(line) + chr(10))


def pooled(make: Callable[[], Bars], last: Kept | None = None) -> Callable[..., str]:
    """`run` on the pool, the bars made in each worker by `make`, after the same pre-flight as
    `ladder.run` (L20): a set whose bars have a gap refuses to start; a missing pound day is its
    cell's named reason, never a refused set. The pre-flight reads the bars in hand, if any."""

    def go(
        home: Path,
        bars: Bars | None,
        pounds: Rates,
        todo: Sequence[Cell],
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        plan: Plan = ladder.FIRST,
    ) -> str:
        ladder_preflight.preflight(todo, make() if bars is None else bars)
        planned(home, plan, began := now(), todo)  #: a refused set writes nothing
        return ladder_pool.run(
            home, make, pounds, todo, lambda: began, plan, last=last
        )  #: one run id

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
    bars = make()  #: the store's bars made once: the set, its pre-flight and the weather read these
    last = Kept(home / FOLDER / f"{EPON.stem}.jsonl")
    said = epon(home, bars, pounds, held, go=pooled(make, last), last=last)
    with ladder_pool.beating(home / FOLDER / f"{EPON.tag}.heartbeat.json", "weather"):
        return said + NL + weather_line(home, bars, held, vix)
