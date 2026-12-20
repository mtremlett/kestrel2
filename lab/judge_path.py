"""judge_path - ONE COMMAND WALKS THE WHOLE PATH, A PLANTED STRATEGY TO A PAPER TICKET, AND NAMES
THE FIRST STEP THAT IS BROKEN (rungs-judge-path-check-end-to-end; his 20 Dec, "why did we not know
half of plumb wasn't built").

Each step is asked in order through that step's own code: the board judges (`judge_board`), the
final judge answers on the board's hand-off (`judge_final.final`), the answer is kept
(`judge_final.record`), the A-GATE count reads it (`feasibility`), promotion names the candidate
(`promotion`), and a paper ticket is made by the desk's one order maker (`orders.size`) and NEVER
SENT: nothing here reaches a broker. The market is planted here, ten funds over `PATH_SESSIONS`
sessions of one fixed seed, in a temporary folder: no network, no live data, no tokens. The board's
standing rungs are taken as given, as its own tests take them: proving a rung is the ladder's job.

`python -m lab.judge_path --json` prints one answer, `{"ok", "first_broken", "steps"}`, each step
asked with its name, whether it answered, its seconds, why it failed and the open plan box that
owns the failure (or `FILE_A_ROW`). No step after the first broken one is asked. It always exits
0: a red answer is data, not a crash."""

from __future__ import annotations

import ast
import contextlib
import io
import json
import logging
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from desk import orders
from desk.command import CAPITAL
from desk.lines import Line
from desk.strategy import Action, Decision
from lab import feasibility, judge_board, judge_final, judge_strategies, promotion

PATH_SESSIONS = 60  #: the planted market's length: about three months of sessions
PATH_SEED = 20  #: the planted market's one seed, so its answer is known
PATH_FIRST = date(2026, 1, 5)  #: the planted market's first session, a Monday
JUDGED = datetime(2026, 12, 20, 12, 0)  #: the day the planted strategy is judged and kept
PATH_FX = Decimal("0.79")  #: pounds per dollar on the planted ticket's day
FILE_A_ROW = "file a row"  #: the owner of a failure no open plan box holds
BOARD_FINAL = "rungs-judge-board-gives-each-strategy-its-final-answer"  #: PLAN's open box


class Broken(Exception):
    """A step that did not answer, and why."""


@dataclass
class Walk:
    """What one walk carries from step to step: the planted market, then each step's answer."""

    data: Path
    strategy: str = ""
    lines: tuple[Line, ...] = ()
    days: tuple[date, ...] = ()
    closes: NDArray[np.int64] = field(default_factory=lambda: np.zeros((0, 0), np.int64))
    cells: dict[str, judge_board.Cell] = field(default_factory=dict)
    said: dict[str, judge_final.Said] = field(default_factory=dict)
    got: judge_final.Final | None = None
    named: tuple[str, ...] = ()

    @property
    def passed(self) -> bool:
        """Whether the final judge passed the planted strategy."""
        return self.got is not None and self.got.verdict is judge_final.Verdict.PASSED


def planted(walk: Walk) -> Walk:
    """The planted market: the board's ten funds rising gently through noise of one seed, closes in
    cents, and the board's first strategy to walk it."""
    days = [
        d for d in (PATH_FIRST + timedelta(n) for n in range(2 * PATH_SESSIONS)) if d.weekday() < 5
    ]
    lines = judge_board.funds()
    moves = np.random.default_rng(PATH_SEED).normal(0.001, 0.01, (PATH_SESSIONS, len(lines)))
    closes = np.round(10_000 * np.exp(np.cumsum(moves, axis=0))).astype(np.int64)
    walk.strategy, walk.lines = next(iter(judge_strategies.THE_FOUR)), lines
    walk.days, walk.closes = tuple(days[:PATH_SESSIONS]), closes
    return walk


def board(walk: Walk) -> None:
    """The market planted, the board asks each of its rungs of the strategy's own holdings, by its
    own hand."""
    planted(walk)
    ask = partial(judge_board._asked, closes=walk.closes, days=walk.days)  #: the board's own asker
    kept = judge_board.extend(
        {}, judge_board.BOARD_RUNGS, ask, JUDGED.date(), names=(walk.strategy,)
    )
    if walk.strategy not in kept:
        raise Broken(f"{walk.strategy}: the board gave no row inside {judge_board.HUNG_AFTER:g}s")
    walk.cells = kept[walk.strategy]


def asks_the_final_judge(source: str) -> bool:
    """Whether the board's code reaches the final judge: an import of `lab.judge_final`."""
    named: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            named |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            named |= {node.module or ""} | {f"{node.module}.{a.name}" for a in node.names}
    return "lab.judge_final" in named


def final(walk: Walk) -> None:
    """The board hands its answers to the final judge, and the final judge answers on them."""
    source = Path(judge_board.__file__).read_text(encoding="utf-8")  # bounded: one source file
    if not asks_the_final_judge(source):
        raise Broken(
            "the board never asks the final judge: lab/judge_board.py calls no judge_final"
        )
    walk.said = {name: judge_final.Said(cell.answer) for name, cell in walk.cells.items()}
    walk.got = judge_final.final(walk.cells, walk.said)


def kept(walk: Walk) -> None:
    """The final answer is kept by its one writer and read back by its one reader."""
    if walk.got is None:
        raise Broken("no final answer was handed on to keep")
    judge_final.record(walk.data, walk.strategy, walk.got, walk.said, JUDGED)
    path = walk.data / judge_final.VERDICTS
    with path.open(encoding="utf-8") as lines:
        rows = [json.loads(text) for text in lines]
    mine = [row for row in rows if row.get("strategy") == walk.strategy]
    if not mine or mine[-1].get("verdict") != walk.got.verdict.value:
        raise Broken(f"{path.name} does not hold {walk.strategy}'s answer {walk.got.verdict.value}")
    if (walk.strategy in judge_final.passed_strategies(path)) != walk.passed:
        raise Broken(f"the one reader disagrees with the kept answer {walk.got.verdict.value}")


def a_gate(walk: Walk) -> None:
    """The A-GATE count reads the kept answer: the strategy named passed exactly when it passed."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = feasibility.main({"KESTREL2_DATA": str(walk.data)}, [])
    said = out.getvalue()
    if code != 0:
        raise Broken(f"the count exited {code}: {said.strip()}")
    if (f"new ladder: {walk.strategy} passed" in said) != walk.passed:
        raise Broken(f"the count says {said.strip()!r} of a {walk.got and walk.got.verdict.value}")


def promoted(walk: Walk) -> None:
    """Promotion names the strategy from a planted plan line: a candidate when it passed, refused
    by name when it did not."""
    plan = f"{{graduate: {walk.strategy}; declared: {PATH_FIRST}; fall: 100; losers: 5}}"
    try:
        named = promotion.named(plan)
    except ValueError as why:
        said = f"promotion cannot name the board's strategy {walk.strategy!r}: {why}"
        raise Broken(said) from why
    if walk.strategy not in named:
        raise Broken(f"promotion's plan reader does not name {walk.strategy!r}")
    try:
        walk.named = tuple(str(one.strategy) for one in promotion.graduates(plan, walk.data))
    except ValueError as why:
        if walk.passed:
            raise Broken(f"promotion refused a passed strategy: {why}") from why
        return
    if not walk.passed or walk.named != (walk.strategy,):
        raise Broken(f"promotion named {walk.named} for an answer of {walk.got}")


def ticket(walk: Walk) -> None:
    """The desk's one order maker makes the strategy's buy of its biggest holding on the last
    session, sized from the one capital number with its stop: made, never sent."""
    weights = judge_strategies.held(walk.strategy, walk.closes)
    if not weights.any():
        raise Broken(f"{walk.strategy} held nothing on the planted market: no ticket to make")
    session, kind = np.unravel_index(int(np.argmax(weights)), weights.shape)
    line, day = walk.lines[int(kind)], walk.days[int(session)]
    price = Decimal(int(walk.closes[int(session), int(kind)])) / 100
    decision = Decision(walk.strategy, line.symbol, day, Action.BUY)
    made = orders.size(decision, line, price, PATH_FX, orders.Settings(CAPITAL), {})
    if made.quantity < 1 or not 0 < made.stop < made.price:
        raise Broken(f"the order maker gave {made}")


#: The path, in order: each step's name, its own code, and the open plan box owning its failure.
STEPS: tuple[tuple[str, Callable[[Walk], None], str], ...] = (
    ("the board judges", board, FILE_A_ROW),
    ("the final judge answers", final, BOARD_FINAL),
    ("the answer is kept", kept, FILE_A_ROW),
    ("the A-GATE count reads it", a_gate, FILE_A_ROW),
    ("promotion names a candidate", promoted, FILE_A_ROW),
    ("a paper ticket is made, never sent", ticket, FILE_A_ROW),
)


def walk(data: Path) -> dict[str, Any]:
    """Ask each step in order, stopping at the first that does not answer; never raises on a
    step's fault, which is the answer's data (its trace logged to stderr for whoever reads it)."""
    steps: list[dict[str, Any]] = []
    state = Walk(data)
    for name, step, box in STEPS:
        start = time.perf_counter()
        try:
            step(state)
        except Exception as why:
            logging.exception("judge_path: %s is broken", name)
            took = time.perf_counter() - start
            steps.append(_step(name, False, took, f"{type(why).__name__}: {why}", box))
            return {"ok": False, "first_broken": name, "steps": steps}
        steps.append(_step(name, True, time.perf_counter() - start, None, None))
    return {"ok": True, "first_broken": None, "steps": steps}


def _step(name: str, ok: bool, seconds: float, why: str | None, box: str | None) -> dict[str, Any]:
    """One step's five parts."""
    return {"name": name, "ok": ok, "seconds": round(seconds, 3), "why": why, "box": box}


def main(argv: Sequence[str]) -> int:
    """The command: the walk in a temporary folder, as JSON with `--json`, else a line a step."""
    with tempfile.TemporaryDirectory(prefix="judge_path_") as folder:
        got = walk(Path(folder))
    if "--json" in argv:
        sys.stdout.write(json.dumps(got) + "\n")
        return 0
    for one in got["steps"]:
        said = "answered" if one["ok"] else f"BROKEN: {one['why']} (box: {one['box']})"
        sys.stdout.write(f"{one['name']}: {said}, {one['seconds']}s\n")
    sys.stdout.write(f"path whole: {got['ok']}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
