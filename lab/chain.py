"""chain - A PUBLISHED SET MAKES ITS VARIANTS: each rule of a set's table that has a catalogue
row is tried at settings fixed here, before any result, and written once (canon B6).

`rulebook.ranges` puts each parameter of a row at its published value and one step either side (x2/3
and x3/2, whole numbers rounded half up), held inside its block's range; a parameter left with
under three values is not ranged. `cells` makes every variant (`lab.variants`) of each such
rule on each line the rule's rows name, over the row's own window. `sweep` runs them by the
ladder's engine under a plan of their own results and heartbeat that shares the set's one
register, so the count every row is judged against includes them all. `report` asks, for
each rule and line, the
centre of the plateau of its variants' first rungs (`lab.plateau`, never the best score) and
writes `<tag>-chain.md` and `.json` beside the set's table, PRE-REVIEW, with the trial count;
a line with no plateau is named so, never dropped.
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from functools import partial
from pathlib import Path
from typing import Any

from desk.lines import LINES, Line
from lab import (
    basket,
    history_bars,
    ladder,
    ladder_pool,
    ladder_sets,
    plateau,
    rulebook,
    trials,
    universe,
    variants,
    verdict,
)
from lab.batch import Bars
from lab.cell import Cell, code_version
from lab.rung import Rates, Verdict
from lab.spec import Spec


def masters(desk: Iterable[Line], research: Iterable[Line]) -> dict[tuple[str, str], Line]:
    """Each line by symbol and venue; a key both lists hold as different lines is refused by
    name, so a desk line is never judged on a research line's bars or costs."""
    made = {(line.symbol, line.venue): line for line in research}
    for line in desk:
        if made.setdefault((line.symbol, line.venue), line) != line:
            raise ValueError(f"{line.symbol} ({line.venue}) is two different lines in the masters")
    return made


#: The masters a set judged its lines from: the desk's own and the research list EPON and LEV read
#: through `history_bars.lines`, so a research line is chained like the desk's 22 (pattern 20).
MASTER = masters(LINES, universe.UNIVERSE)


def _walk(table: Mapping[str, Any]) -> Iterator[tuple[Spec, tuple[str, str], tuple[date, date]]]:
    """Each catalogued, ranged daily rule of the table that its set did not fail (the pooled row's
    answer is not FAIL), with each of its cells' line and window."""
    book, door = rulebook.specs(), rulebook.daily()
    for rule in table["rules"]:
        spec = book.get(rule["rule"])
        if spec is None or spec.name not in door or not rulebook.ranges(spec):
            continue
        if any(
            r["cell"][1:3] == list(basket.NAME) and r.get("answer") == "FAIL" for r in rule["cells"]
        ):
            continue
        for row in rule["cells"]:
            _, symbol, venue, start, end = row["cell"]
            if (symbol, venue) != basket.NAME:  # the pooled line is no line to run a variant on
                yield spec, (symbol, venue), (date.fromisoformat(start), date.fromisoformat(end))


def cells(table: Mapping[str, Any]) -> tuple[Cell, ...]:
    """Every variant of each catalogued rule of the set's table on each of its known lines."""
    made = []
    for spec, key, window in _walk(table):
        if key in MASTER:
            found = variants.variants(replace(spec, ranges=rulebook.ranges(spec)))
            made += [Cell(v.spec.name, MASTER[key], *window) for v in found]
    return tuple(made)


def _plan(tag: str) -> ladder.Plan:
    """The plan of the set `tag`: where its register and results live."""
    return next(p for p in (ladder_sets.EPON, ladder_sets.LEV) if p.tag == tag)


def _running(home: Path, tag: str) -> str:
    """Why the set's pass is running now, or "": a heartbeat under four beats old, unfinished."""
    path = home / ladder.FOLDER / f"{tag}.heartbeat.json"
    if not path.exists():
        return ""
    beat = json.loads(path.read_text("utf-8"))  # bounded: one small heartbeat
    at = datetime.fromisoformat(beat["at"])
    if beat.get("done", 0) >= beat.get("planned", 0):
        return ""
    if datetime.now(UTC) - at > timedelta(seconds=4 * ladder_pool.BEAT_SECONDS):
        return ""
    return f"its heartbeat of {at:%H:%M:%S}, {beat['done']} of {beat['planned']} cells"


def sweep(
    home: Path,
    bars: Bars,
    pounds: Rates,
    tag: str,
    go: Callable[..., str] = ladder_pool.run,
) -> str:
    """The set `tag`'s variants run under a plan of their own tag and results, sharing the set's one
    register, so they are judged against the set's trials plus theirs: the engine's line."""
    plan = _plan(tag)
    if running := _running(home, tag):
        raise ValueError(f"set {tag}'s pass is running: {running}")
    path = home / ladder.FOLDER / "sets" / f"{tag}.json"
    table = json.loads(path.read_text("utf-8"))  # bounded: one set table, written whole
    own = replace(plan, tag=f"{tag}-chain", stem=f"{plan.stem}-chain", register=plan.trials_stem)
    return go(home, bars, pounds, cells(table), plan=own)


def centre(spec: Spec, firsts: Mapping[str, Verdict]) -> plateau.Chosen:
    """The centre of the plateau of the row's variants' first rungs, by variant name: the
    deepest setting, never the best score; its `passed` says whether a plateau stands."""
    ranged = replace(spec, ranges=rulebook.ranges(spec))
    tried = {v.setting: firsts[v.spec.name] for v in variants.variants(ranged)}
    return plateau.choose(tuple(ranged.ranges.values()), tried)


def _line(
    spec: Spec, line: Any, window: tuple[date, date], bars: Bars, pounds: Rates
) -> dict[str, Any]:
    """One rule on one line: the centre of its plateau, or why there is none."""
    own = bars(line)
    ranged = replace(spec, ranges=rulebook.ranges(spec))
    firsts = {}
    try:
        for v in variants.variants(ranged):
            firsts[v.spec.name] = verdict.ready(Cell(v.spec.name, line, *window), own, pounds, ())
    except ladder.FAILED as why:  # a line that waits on data or units is named, not hidden
        return {"line": [line.symbol, line.venue], "plateau": False, "why": f"unjudged: {why}"}
    chosen = centre(spec, firsts)
    names = {v.setting: v.spec.name for v in variants.variants(ranged)}
    found = {"line": [line.symbol, line.venue], "plateau": chosen.passed, "depth": chosen.depth}
    found["centre"] = names[chosen.setting]
    found["why"] = "" if chosen.passed else f"no plateau: deepest setting {chosen.depth} deep"
    return found


def report(home: Path, bars: Bars, pounds: Rates, tag: str) -> Path:
    """`<tag>-chain.md` and `.json` beside the set's table: for each rule and line the centre
    of its variants' plateau, PRE-REVIEW, with the set's trial count."""
    folder = home / ladder.FOLDER / "sets"
    table = json.loads((folder / f"{tag}.json").read_text("utf-8"))  # bounded: one set table
    rows: list[dict[str, Any]] = []
    for spec, (symbol, venue), window in _walk(table):
        if (symbol, venue) not in MASTER:
            why = f"unjudged: {symbol} ({venue}) is in no master the set judged from"
            rows.append({"rule": spec.name, "line": [symbol, venue], "plateau": False, "why": why})
            continue
        rows.append({"rule": spec.name} | _line(spec, MASTER[symbol, venue], window, bars, pounds))
    plan = _plan(tag)  # the register holds the set's rows and its variants: the count they cost
    judged = trials.count(folder.parent / (plan.trials_stem + ".trials.jsonl"), plan.question)
    code = code_version(module="lab.chain")  # the code that made it: B5
    data = {"set": tag, "status": "PRE-REVIEW", "code": code, "trials": judged, "rows": rows}
    out = [f"# SET {tag} chain - PRE-REVIEW", "", f"Made by code {code}.", ""]
    out += [f"Judged against {judged} trials.", ""]
    out += ["| rule | line | centre | depth | note |", "|---|---|---|---|---|"]
    for r in rows:
        cols = [r["rule"], "{} ({})".format(*r["line"]), r.get("centre", "-")]
        out.append("| " + " | ".join([*cols, str(r.get("depth", "-")), r["why"]]) + " |")
    path = folder / f"{tag}-chain.md"
    path.write_text(chr(10).join(out) + chr(10), "utf-8")
    (folder / f"{tag}-chain.json").write_text(json.dumps(data, indent=1), "utf-8")  # the done mark
    return path


def _pooled(
    make: Callable[[], Bars], home: Path, _: object, pounds: Rates, todo: Any, **kw: Any
) -> str:
    """The variants on the pool, the bars made in each worker by `make`."""
    return ladder_pool.run(home, make, pounds, todo, **kw)


def stale(folder: Path, tag: str) -> bool:
    """Whether the set's table is there and its chain is missing or older than the table."""
    table, made = folder / f"{tag}.json", folder / f"{tag}-chain.json"
    return table.exists() and (not made.exists() or made.stat().st_mtime < table.stat().st_mtime)


def _said(folder: Path, tag: str) -> str:
    """The set's line: its variants, the trials it was judged against, the plateaus found."""
    data = json.loads((folder / f"{tag}-chain.json").read_text("utf-8"))  # bounded: one set
    table = json.loads((folder / f"{tag}.json").read_text("utf-8"))  # bounded: one set
    found = sum(bool(r["plateau"]) for r in data["rows"])
    return f"{tag}: {len(cells(table))} variants, {data['trials']} trials, {found} centres"


def main(env: Mapping[str, str]) -> int:
    """The command: each set's table with no chain, or a chain older than it, is chained, one
    line each (variants, trials, centres found); 1 only when a set could not be chained."""
    if not env.get("KESTREL2_DATA"):
        sys.exit("chain: KESTREL2_DATA names no data folder, so the sets have no home")
    home = Path(env["KESTREL2_DATA"])
    folder, failed = home / ladder.FOLDER / "sets", False
    make = partial(history_bars.reader, home)
    for tag in (str(ladder_sets.EPON.tag), str(ladder_sets.LEV.tag)):
        if not stale(folder, tag):
            continue
        try:
            pounds, own = history_bars.pounds(home), make()
            sweep(home, own, pounds, tag, go=partial(_pooled, make))
            report(home, own, pounds, tag)
        except ladder_pool.Stopped as stopped:  #: the runner's own ask: no set starts after it,
            sys.stdout.write(f"{tag}: not chained, {stopped}" + chr(10))  #: each chained next run
            break
        except (ValueError, OSError, KeyError) as why:  # said on its line, and the exit is 1
            sys.stdout.write(f"{tag}: not chained: {why}" + chr(10))
            failed = True
            continue
        sys.stdout.write(_said(folder, tag) + chr(10))
    return int(failed)


if __name__ == "__main__":
    sys.exit(main(os.environ))
