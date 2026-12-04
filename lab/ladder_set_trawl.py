"""ladder_set_trawl - SET TRAWL (B6, LAD-12): each winner of the trawl's board
(`trawl-winners.json`, `lab/trawl_board.py`) through every rung, its rule on its line alone,
judged by set EPON's runner on the pool. ITS LUCK BAR IS THE TRAWL'S, NEVER ONE: before any
cell runs, every trial of each winner's family that the trawl entered (`trawl.trials.jsonl`) is
entered in the set's own register, so each verdict is judged against all of them. A board that
counts more trials than the trawl's register holds is refused, never trusted.
"""

from __future__ import annotations

import json
from pathlib import Path

from lab import ladder, ladder_preflight, market, members, trials
from lab.ladder import Plan
from lab.ladder_set_epon import pooled, store
from lab.ladder_survivors import survivors
from lab.ladder_table import publish
from lab.trawl_board import Winner

TRAWL = Plan(
    "TRAWL", "set TRAWL: does a trawl winner earn on its line through every rung?", "TRAWL"
)
BOARD, TRIALS = "trawl-winners.json", "trawl.trials.jsonl"  #: the trawl's, in the data folder


def winners(home: Path) -> tuple[Winner, ...]:
    """The board's winners as the trawl wrote them; its refused lines are no cells."""
    path = home / BOARD
    if not path.exists():
        raise FileNotFoundError(f"set TRAWL: no {BOARD} in {home}; the trawl's board comes first")
    text = path.read_text(encoding="utf-8")  # bounded: one entry per line and row, rewritten whole
    rows = json.loads(text)["winners"]
    return tuple(Winner(**row | {"setting": tuple(row["setting"])}) for row in rows)


def entered(home: Path, board: tuple[Winner, ...]) -> int:
    """Every trial of each winner's family in the trawl's register, entered in the set's own
    before it runs: the set's count. A winner whose family there is short of its count: refused."""
    register = ladder.begun(home, (), TRAWL)[0].with_suffix(".trials.jsonl")
    kin: set[str] = set()
    for won in board:
        family = trials.family([home / TRIALS], won.rule)
        if len(family) < won.trials:
            raise ValueError(
                f"set TRAWL: {won.row} on {won.line} counts {won.trials} trials, "
                f"the trawl's register holds {len(family)}"
            )
        kin |= family
    return trials.enter(register, TRAWL.question, sorted(kin))


def judge(home: Path) -> str:
    """Set TRAWL: each winner's rule on its line, over its member days, on the pool."""
    board = winners(home)
    make, pounds, held = store(home)
    named = {f"{line.symbol}.{line.venue}": line for line in held}
    if missing := sorted({won.line for won in board} - set(named)):
        raise ValueError(f"set TRAWL: winners on lines the store holds not: {missing}")
    entered(home, board)
    made = [survivors([won.rule], [named[won.line]], members.RECORDS) for won in board]
    todo = tuple(dict.fromkeys(cell for cells, _ in made for cell in cells))
    notes = tuple(dict.fromkeys(note for _, said in made for note in said))
    bars = make()
    left = ladder_preflight.holed(todo, bars, market.named(home))
    todo, notes = tuple(c for c in todo if c not in left), notes + tuple(left.values())
    counts = pooled(make)(home, bars, pounds, todo, plan=TRAWL)
    rules = tuple(dict.fromkeys(won.rule for won in board))
    return publish(home, bars, pounds, (todo, rules, notes), counts, TRAWL, len(named))
