"""transfer - THE GRID'S TRANSFER STUDY: does a rule's best setting on one line earn on the
others? (R-RUNNER-82; the study is a PRE-REVIEW, never a verdict.)

For each rule and each line the store holds, the rule's settings are tried on that line and the
one fitted is the centre of a plateau (`lab/plateau.py`), never the best score, never a lone
peak: a line whose settings show no plateau fits nothing and sends nothing on. The fitted
setting is then scored, by the first rung and the desk's costs, on every OTHER line, so a
setting is judged where it was not chosen. A rule with no other setting than its published one
(the five) has no grid to fit: it is scored as published, on every line, and is named so. Each
daily catalogue row with settings is a family of the chain's grid (`rulebook.ranges`, its
published value and a step either side), each setting the variant `rulebook.rule` resolves.

The cells are run by the batch service into the sweep's own journals, so a stopped study
resumes at the first cell not kept. Nothing is chosen by eye and nothing is promoted: the
study writes `ladder/sets/grid-transfer.md` and `.json` in the data folder, each naming the day
it was made, the code version and a run id, and ends with one line of counts.
`python -m lab.transfer STORE KEPT DATA`.
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from itertools import product
from pathlib import Path
from typing import Any

from desk.bars import LIVE
from desk.command import CAPITAL
from desk.lines import Line
from desk.orders import Settings
from desk.strategy import STRATEGIES
from lab import (
    batch,
    cell,
    history_bars,
    ladder,
    ladder_parts,
    plateau,
    rulebook,
    rung,
    sweep,
    trawl,
)
from lab.batch import Bars, Failed
from lab.cell import Cell
from lab.plateau import Grid, Setting
from lab.reproduce import Reproduction
from lab.rung import Rates, Verdict
from lab.spec import Spec

LABEL = "PRE-REVIEW"
FOLDER, NAME = Path("ladder") / "sets", "grid-transfer"
#: Strategies on one line, each judged by the first rung; where not judged, why in words.
Score = Callable[[Sequence[str], Line], Mapping[str, Verdict | str]]


@dataclass(frozen=True)
class Family:
    """A rule and the settings tried: its grid (empty: the published setting alone), and the
    name of the strategy the desk's engine makes at a setting."""

    rule: str
    grid: Grid
    named: Callable[[Setting], str]


@dataclass(frozen=True)
class Row:
    """One setting of one rule scored on one line."""

    rule: str
    fitted: str | None  #: the line the setting was fitted on; None where it is as published
    setting: Setting
    line: str
    t: Decimal | None
    answer: str | None  #: None where the cell could not be judged; REFUSED where sizing declined
    refusal: str | None = None  #: the desk's refusal (REFUSED), or why no answer (pattern 10)
    tried: int = 1  #: the settings this one was picked from (its grid's size); 1 as published


@dataclass(frozen=True)
class Study:
    """Every score the study made, and how many lines fitted and how many did not."""

    rows: tuple[Row, ...]
    fits: int  #: lines with a plateau, whose centre went on to the others
    bare: int  #: lines whose settings showed no plateau: nothing fitted, nothing sent on
    unfitted: tuple[str, ...] = ()  #: one "<rule> on <line>: <why>" per bare line (pattern 10)


def families() -> tuple[Family, ...]:
    """The desk's five at their published setting, then each daily catalogue row with settings:
    its grid the chain's, each setting named the variant the book resolves."""

    def published(name: str) -> Callable[[Setting], str]:
        return lambda _setting: name

    def variant(row: Spec, keys: Sequence[tuple[str, str]]) -> Callable[[Setting], str]:
        def named(setting: Setting) -> str:
            at = ",".join(f"{p}.{k}={v}" for (p, k), v in zip(keys, setting, strict=True))
            return f"{row.name}[{at}]"

        return named

    made = [Family(name, (), published(name)) for name in STRATEGIES]
    book = rulebook.specs()
    for name, row in trawl.daily_rows(
        book
    ).items():  # own prices only: a ratio rule is never fitted on shares
        grid = (
            rulebook.ranges(row) if not row.order and name not in STRATEGIES else {}
        )  # an order rule is no chain grid
        if grid:
            made.append(Family(name, tuple(grid.values()), variant(book[name], tuple(grid))))
    return tuple(made)


def _row(
    family: Family,
    fitted: Line | None,
    setting: Setting,
    line: Line,
    said: Mapping[Line, Mapping[str, Verdict | str]],
    tried: int = 1,
) -> Row:
    found = said[line][family.named(setting)]
    on = f"{line.symbol} on {line.venue}"
    at = None if fitted is None else f"{fitted.symbol} on {fitted.venue}"
    if isinstance(found, str):
        return Row(family.rule, at, setting, on, None, None, found, tried)
    answer = "REFUSED" if found.refused else found.answer.name
    return Row(family.rule, at, setting, on, found.t, answer, found.refusal, tried)


def study(kinds: Sequence[Family], lines: Sequence[Line], asking: Score) -> Study:
    """Each rule's settings fitted on each line and scored on all the others; a rule with no
    grid scored as published on every line. Each line is asked once, for every name at once."""
    names = tuple(
        dict.fromkeys(
            family.named(s)
            for family in kinds
            for s in (product(*family.grid) if family.grid else [()])
        )
    )
    said = {line: asking(names, line) for line in lines}
    rows: list[Row] = []
    fits = 0
    unfitted: list[str] = []
    for family in kinds:
        if not family.grid:
            rows += [_row(family, None, (), line, said) for line in lines]
            continue
        for line in lines:
            grid = {s: said[line][family.named(s)] for s in product(*family.grid)}
            surface = {s: v for s, v in grid.items() if isinstance(v, Verdict)}
            chosen = plateau.choose(family.grid, surface) if surface else None
            if chosen is None or not chosen.passed:
                why = (
                    next(str(v) for v in grid.values())
                    if chosen is None
                    else f"no plateau, {chosen.depth} deep"
                )
                unfitted.append(f"{family.rule} on {line.symbol} on {line.venue}: {why}")
                continue
            fits += 1
            rows += [
                _row(family, line, chosen.setting, o, said, len(grid)) for o in lines if o != line
            ]
    return Study(tuple(rows), fits, len(unfitted), tuple(unfitted))


def scorer(path: Path, kept: Path, rates: Rates, door: Bars) -> Score:
    """The first rung's verdict on a strategy and a line, its bars from the history database
    at path, its cell kept in the sweep's journal of that line under kept, over the ladder's
    one window. A rule judged behind its authors' figures is judged behind its reproductions,
    made once from the ladder's door."""
    settings = Settings(CAPITAL)
    behind: dict[str, tuple[Reproduction, ...]] = {}

    bars = sweep.reader(path)

    def score(names: Sequence[str], line: Line) -> dict[str, Verdict | str]:
        try:
            todo = [Cell(name, line, ladder.START, ladder.END) for name in names]
            sweep.journal(kept, line).parent.mkdir(parents=True, exist_ok=True)
            outcomes = batch.run(todo, bars, sweep.journal(kept, line))
            held = bars(line)
            said: dict[str, Verdict | str] = {}
            for name, outcome in zip(names, outcomes, strict=True):
                if isinstance(outcome, Failed):
                    said[name] = f"the cell failed: {outcome.error}"
                    continue
                try:  # one rule's fault is that rule's words; the line's other rules are scored
                    made = ladder_parts._made(name, behind, door)
                    said[name] = rung.judge(outcome, held, settings, rates, made)
                except ladder.FAILED as error:
                    said[name] = f"{type(error).__name__}: {error}"
            return said
        except ladder.FAILED as error:  # a line its bars or rates cannot judge: said, never guessed
            return dict.fromkeys(names, f"{type(error).__name__}: {error}")

    return score


def counts(done: Study, lines: int) -> str:
    """The study's one line of counts."""
    said = Counter(row.answer or "NONE" for row in done.rows)
    answers = ", ".join(f"{name} {n}" for name, n in sorted(said.items()))
    return (
        f"grid transfer study {LABEL}: {lines} lines, {len(done.rows)} scores ({answers}); "
        f"{done.fits} fits sent to other lines, {done.bare} lines with no plateau"
    )


def report(done: Study, lines: int) -> tuple[str, dict[str, Any]]:
    """The study as a page and as data, both labelled."""
    table = [
        "| rule | fitted on | setting | tried | scored on | t | answer |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in done.rows:
        answer = f"{r.answer or 'NONE'}: {r.refusal}" if r.refusal else r.answer
        cells = (r.rule, r.fitted or "as published", r.setting, r.tried, r.line, r.t, answer)
        table.append("| " + " | ".join(str(c) for c in cells) + " |")
    head = [f"# Grid transfer study ({LABEL})", "", counts(done, lines), ""]
    named = [f"- {u}" for u in done.unfitted]
    rows = [
        {**vars(r), "setting": [str(v) for v in r.setting], "t": None if r.t is None else str(r.t)}
        for r in done.rows
    ]
    data = {
        "label": LABEL,
        "lines": lines,
        "fits": done.fits,
        "bare": done.bare,
        "unfitted": list(done.unfitted),
        "rows": rows,
    }
    return "\n".join([*head, *table, "", *named, ""]), data


def dated(page: str, data: dict[str, Any], made: datetime) -> tuple[str, dict[str, Any]]:
    """The study named by the day it was made, the code that made it and a run id, so a stale
    study is never told again as today's (canon B5)."""
    code = cell.code_version(module="lab.transfer")  #: by name: as a command it is __main__
    run = hashlib.sha256(json.dumps([made.isoformat(), code, data]).encode()).hexdigest()
    stamp = {"made": made.isoformat(), "code": code, "run": run}
    title, rest = page.split("\n", 1)
    return f"{title}\n\nMade {made.isoformat()}, code {code}, run {run}\n{rest}", stamp | data


def main(argv: Sequence[str], now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
    """The study over every line the store holds, written under DATA, dated by `now` when it
    ends, its counts printed."""
    root, kept, data = (Path(folder).resolve() for folder in argv[:3])
    lines = sweep.held(root)
    with sweep.alone(kept):
        done = study(
            families(),
            lines,
            scorer(data / LIVE, kept, history_bars.pounds(data), history_bars.reader(data)),
        )
    page, rows = dated(*report(done, len(lines)), now())
    (data / FOLDER).mkdir(parents=True, exist_ok=True)
    for suffix, text in ((".md", page), (".json", json.dumps(rows, indent=1))):
        made = data / FOLDER / (NAME + suffix + ".new")
        made.write_text(text, encoding="utf-8")
        made.replace(made.with_suffix(""))
    sys.stdout.write(counts(done, len(lines)) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
