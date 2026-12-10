"""ladder_preflight - THE SET RUNNER'S PRE-FLIGHT (L20): each line a set's cells read, its own (or
its proxy's) and its market's, read once; a gap in a line's bars refuses the set, a day with no
pound rate is its cell's named reason. Split out of `lab/ladder.py` (O79), which runs it before
anything is written; it never imports the ladder. `refusals` is EPON's rehearsal (no cell run),
`python -m lab.ladder_preflight` the runner's call at each landing (rungs-epon-preflight-seconds)
"""

from __future__ import annotations

import importlib
import os
import re
import sys
from collections.abc import Iterator, Mapping, Sequence
from datetime import date
from functools import lru_cache
from pathlib import Path

from desk.lines import Line
from desk.store import Bar
from lab import folds, market, progress, rung
from lab.batch import Bars
from lab.cell import Cell
from lab.ladder_parts import FAILED, MARKETS, _resolve
from lab.market import Named
from lab.rung import Rates


def inputs(todo: Sequence[Cell], bars: Bars) -> Iterator[tuple[Cell, Sequence[Bar]]]:
    """Each line the set's cells read, its own (or its proxy's) and its market's, from the cell's
    start to the own line's last bar by the window's end (`market.reach`), once, one at a time:
    the set runner's pre-flight (L20). A line whose bars cannot be read is its cell's to say."""
    seen, asked = set[tuple[str, date, date]](), set[tuple[Line, date, date]]()
    for one in todo:
        if (one.line, one.start, one.end) in asked:  #: a line's window is read once, not per rule
            continue
        asked.add((one.line, one.start, one.end))
        try:
            c, own, _ = _resolve(one, bars)
            beside, held = _market(c, bars)
        except FAILED:
            continue
        if (to := market.reach(own, c.start, c.end)) is None:
            continue  #: it reads no bar: its cell's to say
        for line, read in ((c.line, own), (beside, held)):  #: both to the line's last bar read
            if (line.symbol, c.start, to) not in seen:
                seen.add((line.symbol, c.start, to))
                yield Cell(c.strategy, line, c.start, to), read


def preflight(todo: Sequence[Cell], bars: Bars) -> None:
    """The set runner's pre-flight (L20) over every line of `inputs`: a gap in a line's bars
    refuses the set; a day with no pound rate does not, it is its cell's named reason
    (`_unrated`), judged again once the one writer fills it from the stored DEXUSUK series
    (`desk/backfill.py`), and never hides the same line's missing session (O95 I2)."""
    folds.preflight(inputs(todo, bars))


#: How a line the set leaves out for a hole no source holds begins its note (R-RUNNER-575).
LEFT_OUT = "left out"


def holed(todo: Sequence[Cell], bars: Bars, known: Named) -> dict[Cell, str]:
    """R-RUNNER-575: each cell whose own line (or its proxy), or its market, has a hole in its
    window that the greenkeeper named (`market.named`), with why: no source holds it, so no fill
    will open the set, and the line is not whole to judge; the set leaves those cells out, each
    named, and judges the rest. A hole no one named still refuses the set (`preflight`)."""
    said: dict[tuple[Line, date, date], str | None] = {}
    for one in todo:
        if (key := (one.line, one.start, one.end)) not in said:  #: a line's window, read once
            said[key] = _named(one, bars, known)
    return {one: why for one in todo if (why := said[(one.line, one.start, one.end)])}


def _market(c: Cell, bars: Bars) -> tuple[Line, Sequence[Bar]]:
    """The market the cell's line is judged beside (`MARKETS`, by its venue), with its bars."""
    beside = market.line_for(MARKETS[c.line.venue])
    return beside, bars(beside)


def _named(one: Cell, bars: Bars, known: Named) -> str | None:
    """The named holes in the bars the cell reads, its own line's (or its proxy's) and then its
    market's (rungs-market-hole-named), from its start as the pre-flight reads them (a line listed
    after its window began, AMCR in June 2019) to the day it reads to (`market.reach`), said;
    None when it has none."""
    try:
        c, own, _ = _resolve(one, bars)
    except FAILED:
        return None  #: its bars cannot be read: its cell's to say, as it does now
    if (to := market.reach(own, c.start, c.end)) is None:
        return None  #: it reads no bar: its cell's to say

    def read() -> Iterator[tuple[Line, Sequence[Bar], str]]:
        yield c.line, own, ""
        beside, held = _market(c, bars)  #: read only when its own line has none
        yield beside, held, f"its market {beside.symbol}'s "

    try:
        for line, held, whose in read():
            named = known.get(line.symbol, ())  #: the pre-flight's own window (`market.holes`)
            if lost := [day for day in market.holes(line, held, c.start, to) if day in named]:
                count = f"{len(lost)} session{'s' * (len(lost) > 1)}"
                said = f"{count} no source holds (the greenkeeper's), the first "
                return f"{one.line.symbol} ({one.line.venue}): {LEFT_OUT}, {whose}{said}{lost[0]}"
    except FAILED:
        return None  #: its market cannot be read: its cell's to say
    return None


def _unrated(c: Cell, read: Sequence[tuple[Line, Sequence[Bar]]], pounds: Rates) -> str | None:
    """The first day in the cell's window one of its lines has a bar and no rate of pounds, named
    as a gap; None when every such day has its rate."""
    for line, bar in ((line, bar) for line, held in read for bar in held):
        try:
            if c.start <= bar.day <= c.end:
                rung.rate(line, pounds, bar.day)
        except ValueError as gap:  #: named, never passed over: the cell's reason
            return f"a gap in the pound's rates, to be filled from DEXUSUK: {gap}"
    return None


def _priced(bars: Bars, pounds: Rates, rule: str, todo: Sequence[Cell]) -> Bars:
    """The rule's lines as its pooled folds read them: a line with a day unrated in its own cell's
    window (a proxy, in the widest of the rule's) raises, so the pool leaves it out and its gap is
    its own cell's reason, never a FAULT in the folds of the lines beside it."""
    mine = [one for one in todo if one.strategy == rule]

    def read(line: Line) -> Sequence[Bar]:
        own = [one for one in mine if one.line == line] or mine
        span = Cell(rule, line, min(o.start for o in own), max(o.end for o in own))
        if gap := _unrated(span, ((line, held := bars(line)),), pounds):
            raise ValueError(gap)
        return held

    return read


#: EPON's gate in `docs/PLAN.md`: the set starts once each box its `after:` names is ticked.
GATE = "rungs-epon-first"


def refusals(plan: str, todo: Sequence[Cell], bars: Bars, known: Named) -> tuple[str, ...]:
    """Why set EPON would not start on main now, each named, without running a cell: each open
    (or missing) box of its gate, each gap in the lines it reads (a hole the greenkeeper named
    is left out, as the set leaves it, `holed`), the pool not importable. Empty: it would start."""
    note = re.search(rf"\{{id:\s*{GATE};[^}}]*?after:([^;}}]+)", plan)
    if note is None:
        return (f"the plan holds no gate box {GATE}",)
    ticked = {box.key: box.ticked for box in progress.boxes(plan)}
    said = [
        f"the gate's box {one} is {'missing' if ticked.get(key) is None else 'open'}"
        for one in (one.strip() for one in note[1].split(","))
        if not ticked.get(key := f"id:{one}")
    ]
    read, lines = lru_cache(maxsize=8)(bars), dict[tuple[Line, date, date], list[Cell]]()
    for one in todo:  #: a line's window at a time, its bars (and its market's) read once
        lines.setdefault((one.line, one.start, one.end), []).append(one)
    for cells in lines.values():
        left = holed(cells, read, known)
        said += folds.gaps(inputs([one for one in cells if one not in left], read))
    return tuple(dict.fromkeys([*said, *_pool()]))  #: a market beside many lines, said once


def _pool() -> list[str]:
    """The pool not importable, named, never passed over: the set could not start it."""
    try:
        importlib.import_module("lab.ladder_pool")
    except ImportError as why:
        return [f"the pool cannot be imported: {why}"]
    return []


def main(env: Mapping[str, str], plan: Path = Path(progress.PLAN)) -> int:
    """The runner's call at each landing: EPON's cells on the store's lines (`ladder_set_epon`),
    their `refusals` one a line, or that it would start; 1 when it would not."""
    if pool := _pool():  #: the set's own modules import the pool: named before they are
        sys.stdout.write(pool[0] + chr(10))
        return 1
    from lab import ladder_set_epon, members  # it imports this module
    from lab.ladder_epon import eponymous
    from lab.ladder_survivors import survivors

    if not env.get("KESTREL2_DATA"):
        sys.exit("ladder_preflight: KESTREL2_DATA names no data folder, so EPON has no store")
    home = Path(env["KESTREL2_DATA"])
    make, _, held = ladder_set_epon.store(home)
    todo, _ = survivors(eponymous(), held, members.RECORDS)
    text = plan.read_text("utf-8")  # bounded: one repository document, as `progress` reads it
    said = refusals(text, todo, make(), market.named(home))
    sys.stdout.write(chr(10).join(said or ("EPON would start",)) + chr(10))
    return int(bool(said))


if __name__ == "__main__":
    sys.exit(main(os.environ))
