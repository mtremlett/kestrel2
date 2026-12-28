"""bars_refused - WHAT THE ONE WRITER SAYS OF A DAILY BAR IT REFUSES, split from desk/bars.py:
why it is not kept, and whether it is only a doubted re-answer, which is noted and no fault."""

from __future__ import annotations

import sqlite3
import sys
from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from desk.bars_parts import over_given
from desk.bars_schema import Source
from desk.bars_units import LEAP, NEIGHBOUR, refusal
from desk.lines import Line
from desk.store import Bar


def judged(
    held: sqlite3.Connection,
    line: Line,
    key: tuple[str, ...],
    at: int,
    bar: Bar,
    source: Source,
    given: frozenset[int],
    order: Sequence[tuple[int, Decimal, bool]],
    row: tuple[Any, ...] | None,
) -> tuple[str, bool]:
    """A daily bar's refusal named by line and day ("" when it is kept), and whether it is a
    doubted re-answer. A recorded split, move or change of quote is not judged. `given` and
    `order` are the write's own days; `row` is the day's held row, if any."""
    if bar.day in {d for d, _ in line.splits} | {d for d, _ in line.real_moves} | line.requoted:
        return "", False
    why = refusal(held, line, key, at, bar, source, given)
    if not why and over_given(order, at, bar.close):
        why = "in another unit from the days given beside it"
    if not why:
        return "", False
    told = f"{line.symbol} on {line.venue}: {bar.day} from {source.value} is {why}: not kept"
    return told, source is Source.ARCHIVE and _reanswered(held, key, at, bar.close, row)


def _reanswered(
    held: sqlite3.Connection,
    key: tuple[str, ...],
    at: int,
    close: Decimal,
    row: tuple[Any, ...] | None,
) -> bool:
    """Is the close in another unit from the day's held one, and that one in the unit of a day
    held beside it? With no day held, or none beside it, it cannot be told: False."""
    if row is None or _alike(close, Decimal(row[4])):
        return False
    for side in (("<", "DESC"), (">", "ASC")):
        near = held.execute(NEIGHBOUR.format(*side), (*key, at, *key)).fetchone()
        if near and _alike(Decimal(row[4]), Decimal(near[0])):
            return True
    return False


def _alike(close: Decimal, other: Decimal) -> bool:
    """Are two closes in one unit: neither over LEAP times the other?"""
    return other / LEAP <= close <= other * LEAP


def tell(astray: Sequence[str], doubted: Sequence[str]) -> None:
    """A round's refused days, told: the doubted re-answers as notes, the others as faults."""
    for note in doubted:
        sys.stderr.write(f"doubted re-answer: {note}\n")
    for note in astray:
        sys.stderr.write(f"FAULT {note}\n")
