"""search_run - THE ONE RUN OF THE FROZEN STRATEGY LIST.

The nine rules are asked once each in the list's own order and every answer is kept, one row a
rule; a rule that faults leaves a row naming it and the rest are still asked. The run is refused,
nothing asked and nothing kept, while a rule is not frozen under its present code or the ladder's
pass rates are not counted as it now stands, and once made it is never made again."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import NamedTuple

from lab import history_bars, judge_board, judge_counted, search_door
from lab.judge_board import Refused
from lab.judge_kept import Store

ROWS_FILE = Path(
    "judge", "search_run.jsonl"
)  #: the run's rows, one line a rule, under KESTREL2_DATA
ORDER = (
    "permanent trend",
    "winter",
    "mix control",
    "risk trend",
    "dual bonds",
    "trend speeds",
    "canary",
    "bonds agree",
    "chosen mix",
)  #: F1 to F9, fixed beforehand


class Row(NamedTuple):
    """What the board said of one rule, or the fault that stopped it."""

    rule: str
    said: tuple[str, ...]
    fault: str


def kept(data: Path) -> tuple[Row, ...]:
    """The rows of the run, none before it is made."""
    path = data / ROWS_FILE
    if not path.exists():
        return ()
    with path.open(encoding="utf-8") as lines:
        return tuple(Row(r["rule"], tuple(r["said"]), r["fault"]) for r in map(json.loads, lines))


def run(ask: Callable[[str], tuple[str, ...]], data: Path) -> tuple[Row, ...]:
    """Ask each rule once in `ORDER` and keep every row; refused first if a run was made, a rule
    may not be judged or the ladder is not counted, and a refusal from `ask` keeps nothing."""
    if kept(data):
        raise Refused("the one run was already made; its rows stand")
    for name in ORDER:
        if (why := search_door.refusal(name)) is not None:
            raise Refused(f"{name}: {why}")
    if not (standing := judge_counted.standing(data)).proven:
        raise Refused(f"the ladder's pass rates are {standing.why}")
    rows: list[Row] = []
    for name in ORDER:
        try:
            rows.append(Row(name, tuple(ask(name)), ""))
        except Refused:
            raise
        except (
            ValueError,
            LookupError,
            ArithmeticError,
        ) as why:  # the rule's own row, the rest asked
            rows.append(Row(name, (), f"{type(why).__name__}: {why}"))
    path = data / ROWS_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as out:
        out.writelines(json.dumps(row._asdict()) + "\n" for row in rows)
    return tuple(rows)


def main(data: Path, judged: date) -> tuple[Row, ...]:
    """The one run on the store's prices under `data`: the board's own command is asked for each
    rule by name with the day judged, each final answer kept under `data` as the board keeps it."""
    bars, store = history_bars.reader(data), Store(data / "judge_kept")
    return run(
        lambda name: judge_board.command(bars, judged, store=store, only=name, keep=data), data
    )
