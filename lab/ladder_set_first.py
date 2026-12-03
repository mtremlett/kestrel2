"""ladder_set_first - set 1 on the pool: each published rule on the lines it declares, whole (none
corrected for survivorship), its table published as every set's is (L16).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

from lab import ladder
from lab.batch import Bars
from lab.cell import Cell
from lab.ladder_set_epon import pooled, store
from lab.ladder_survivors import NOT_CORRECTED
from lab.ladder_table import publish
from lab.rung import Rates


def first(
    home: Path,
    make: Callable[[], Bars],
    pounds: Rates,
    todo: Sequence[Cell] | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> str:
    """Set 1 on the pool, each published rule on the lines it declares, whole (none corrected
    for survivorship), its table published as every set's is (L16)."""
    todo = ladder.cells() if todo is None else todo
    counts = pooled(make)(home, None, pounds, todo, now, ladder.FIRST)
    rules = tuple(dict.fromkeys(c.strategy for c in todo))
    notes = tuple(
        f"{one.symbol} ({one.venue}): {NOT_CORRECTED}"
        for one in dict.fromkeys(c.line for c in todo)
    )
    return publish(home, make(), pounds, (todo, rules, notes), counts, ladder.FIRST, len(notes))


def judge(home: Path) -> str:
    """Set 1 on the store's bars."""
    make, pounds, _ = store(home)
    return first(home, make, pounds)
