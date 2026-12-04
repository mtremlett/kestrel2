"""trawl - THE PASS: `python -m lab.trawl <preset> STORE KEPT DATA` runs every row of the spec
book at the preset's settings (`lab.presets`), on the lines its rule declares and on every line
the store holds, at every span the row trades, through the grid's auto-tune: a ticker to a worker,
each cell kept by its code's and its bars' versions (`lab.batch`), so a second pass runs only
what a change has touched (LAD-13, BT-04).

EVERY SETTING IS A TRIAL BEFORE ITS RUN (LAD-12, BT-08). `plan` makes the cells and the names
of the trials together, and `run` enters the trials in the register (`lab.trials`, in the data
folder) before it hands the first cell to a worker: a cell that fails or never runs has been
counted already. A row's trials are one question, `trawl <row>`, opened once. A setting is
entered once for each stop overlay laid over it (`presets.Overlay`), so the correction counts
the stops tried; the cell is run once for the setting, the overlay's own run being the
engine's to come. A row with no ranges is run as written, one trial. A row trades the span its
rule declares (`Declared.bar`): today the daily one, the only one the cell can run.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from functools import partial
from pathlib import Path

from desk import archive, bars
from desk.lines import Line
from desk.spans import DAILY
from lab import batch, presets, rulebook, sweep, trials, tune, variants
from lab.cell import Cell
from lab.spec import Spec, SpecRule

SEED = 1  #: the draw of the interior values: fixed, so a second pass is the first's cells
Go = Callable[[Sequence[Line], Callable[[Sequence[Line]], None]], tune.Report[Line]]


@dataclass(frozen=True)
class Plan:
    """What a pass will do: its cells by line, and the trials to count before the first runs."""

    cells: Mapping[Line, tuple[Cell, ...]]  #: each line's cells, a setting once whatever its stop
    trials: Mapping[str, tuple[str, ...]]  #: each question (a row's) and every trial under it


def settings(spec: Spec, preset: presets.Preset) -> dict[str, tuple[presets.Overlay, ...]]:
    """The strategy names the row's pass runs, each with the stops tried over it; a row with
    no ranges is its own one name, with no stop laid over it."""
    if not spec.ranges:
        return {spec.name: (presets.Overlay.NONE,)}
    named = {v.setting: v.spec.name for v in variants.variants(spec)}
    made: dict[str, list[presets.Overlay]] = {}
    for one in presets.settings(spec, preset, SEED):
        made.setdefault(named[one.values], []).append(one.stop)
    return {name: tuple(stops) for name, stops in made.items()}


def label(cell: Cell, stop: presets.Overlay) -> str:
    """The trial of a cell under a stop: the cell's own name when none is laid over it."""
    return trials.name(cell) + ("" if stop is presets.Overlay.NONE else f", {stop.value} stop")


def plan(
    book: Mapping[str, Spec],
    preset: presets.Preset,
    lines: Sequence[Line],
    start: date,
    end: date,
) -> Plan:
    """Every cell of the pass and every trial it will try, from the book's rows and the lines."""
    cells: dict[Line, list[Cell]] = {line: [] for line in dict.fromkeys(lines)}
    asked: dict[str, list[str]] = {}
    for spec in book.values():
        for name, stops in settings(spec, preset).items():
            for line, made in cells.items():
                one = Cell(name, line, start, end, span=DAILY)
                made.append(one)
                asked.setdefault(f"trawl {spec.name}", []).extend(label(one, s) for s in stops)
    return Plan(
        {line: tuple(made) for line, made in cells.items()}, {q: tuple(t) for q, t in asked.items()}
    )


def opened(register: Path, question: str) -> None:
    """The question asked of the register once: a second pass finds it open and adds to it."""
    try:
        trials.count(register, question)
    except ValueError:  # "never asked" is the register's one word for a new question
        trials.ask(register, question)


def hours_left(done: int, total: int, seconds: float) -> float | None:
    """The hours the cells not yet done will take at the rate so far; None before any is done."""
    return (total - done) * seconds / done / 3600 if done and seconds > 0 else None


def tick(progress: Path, line: Line, cells: int, now: float, total: int) -> str:
    """Mark a ticker finished in the pass's progress folder (an empty file named for its venue,
    symbol and cells: one writer a name, so workers never share a write, and a ticker run
    twice is one mark) and say the pass's cells done, rate and hours left (A4). The start
    is the folder's own `start` file."""
    (progress / f"{line.venue}.{line.symbol}.{cells}").touch()
    marks = [
        int(mark.name.rsplit(".", 1)[1]) for mark in progress.iterdir() if mark.name != "start"
    ]  # bounded: one mark a ticker, the folder made anew each pass
    done, seconds = sum(marks), now - (progress / "start").stat().st_mtime
    left = hours_left(done, total, seconds)
    rate = f"{done / seconds:.2f} cells/s, {left:.1f} h left" if left is not None else "no rate yet"
    return f"trawl {progress.stem}: {done}/{total} cells, {rate}"


def work(
    path: Path,
    kept: Path,
    cells: Mapping[Line, tuple[Cell, ...]],
    progress: Path,
    lines: Sequence[Line],
) -> None:
    """A worker's work: each ticker's bars read once from the history database at path, its
    cells run on them, each outcome kept in the ticker's journal as it finishes, and the
    pass's progress said after each ticker."""
    read = sweep.reader(path)
    total = sum(len(made) for made in cells.values())
    for line in lines:
        sweep.journal(kept, line).parent.mkdir(parents=True, exist_ok=True)
        batch.run(cells[line], read, sweep.journal(kept, line))
        sys.stderr.write(tick(progress, line, len(cells[line]), time.time(), total) + "\n")


def home(kept: Path, preset: presets.Preset) -> Path:
    """The folder of one preset's journals; the one register serves every preset."""
    return kept / preset.name.lower()


def run(
    book: Mapping[str, Spec],
    preset: presets.Preset,
    lines: Sequence[Line],
    window: tuple[date, date],
    register: Path,
    path: Path,
    kept: Path,
    go: Go,
) -> tune.Report[Line]:
    """One pass: the trials of every setting entered, then every cell run through `go` (the
    auto-tune), in journals under kept for this preset; a second pass on them is refused."""
    made = plan(book, preset, lines, *window)
    for question, names in made.trials.items():
        opened(register, question)
        trials.enter(register, question, names)
    mine = home(kept, preset)
    mine.mkdir(parents=True, exist_ok=True)
    progress = mine.with_suffix(".progress")
    with sweep.alone(mine):
        if progress.exists():
            shutil.rmtree(progress)  # an earlier pass's marks, cleared under the lock
        progress.mkdir()
        (progress / "start").touch()
        return go(list(made.cells), partial(work, path, mine, made.cells, progress))


def main(argv: Sequence[str]) -> None:
    """One pass at the preset over the archive's first day to today, its count written out."""
    parser = argparse.ArgumentParser(description="the trawl's pass")
    parser.add_argument("preset", choices=[p.name.lower() for p in presets.Preset])
    for name in ("store", "kept", "data"):  # absolute: a worker's process starts elsewhere
        parser.add_argument(name, type=lambda folder: Path(folder).resolve())
    args = parser.parse_args(argv)
    register = args.data / "trawl.trials.jsonl"
    if not register.exists():
        if held := [
            h for p in presets.Preset if (h := home(args.kept, p)).exists() and any(h.iterdir())
        ]:
            raise RuntimeError(f"trawl: {register} is missing but {held[0]} holds earlier runs")
        trials.start(register)
    now = datetime.now(UTC)
    lines = tuple(dict.fromkeys((*SpecRule.declared.universe, *sweep.held(args.store))))
    machine, threads = tune.windows(), sweep.workers(now)

    def go(todo: Sequence[Line], each: Callable[[Sequence[Line]], None]) -> tune.Report[Line]:
        return tune.run(todo, each, machine, args.data, threads)

    report = run(
        rulebook.specs(),
        presets.Preset[args.preset.upper()],
        lines,
        (archive.SINCE, now.date()),
        register,
        args.data / bars.LIVE,
        args.kept,
        go,
    )
    died = [f"{line.symbol} on {line.venue}" for line in report.died]
    sys.stdout.write(json.dumps({"preset": args.preset, "died": died}) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
