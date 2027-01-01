"""bars_refused - WHAT THE ONE WRITER SAYS OF A DAILY BAR IT REFUSES, split from desk/bars.py:
why it is not kept, and whether it is only a doubted re-answer, which is noted and no fault."""

from __future__ import annotations

import sqlite3
import sys
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import Any

from desk.bars_double import about_double
from desk.bars_form import form
from desk.bars_parts import Written, over_given
from desk.bars_pound import Day, apart
from desk.bars_schema import Source
from desk.bars_units import LEAP, NEIGHBOUR, refusal
from desk.lines import POUND, Line
from desk.spans import DAILY
from desk.store import Bar

#: A line's closes held from one day to another, the withdrawn left out.
CLOSES_HELD = (
    "SELECT at, close FROM bar WHERE venue = ? AND symbol = ? AND span = ? AND at BETWEEN ? AND ?"
    " AND at NOT IN (SELECT at FROM withdrawn WHERE venue = ? AND symbol = ? AND span = ?)"
)


def in_dollars(
    held: sqlite3.Connection, line: Line, key: tuple[str, ...], source: Source, order: Written
) -> frozenset[int]:
    """The days of one write that stand from its others, and from those held among and next to
    them, by the pound's rate (`bars_pound.apart`): a plain pound line's, never the broker's. A day
    with no stored rate shows no step, and one in another unit by over three times is left out."""
    broker = source in (Source.IBKR, Source.IBKR_STORE, Source.IBKR_DAILY)
    if not order or broker or line.currency != "GBP" or line.leverage != 1:
        return frozenset()
    ends = [order[0][0], order[-1][0]]
    for n, side in enumerate((("<", "DESC"), (">", "ASC"))):
        row = held.execute(NEIGHBOUR.format(*side), (*key, ends[n], *key)).fetchone()
        ends[n] = row[2] if row else ends[n]
    kept = {at: Decimal(c) for at, c in held.execute(CLOSES_HELD, (*key, *ends, *key))}
    known = {d for d, _ in line.splits} | {d for d, _ in line.real_moves} | line.requoted
    days = {
        at: Day(at, close, date.fromordinal(at) in known, True)
        for at, close in kept.items()
        if close > 0
    }
    for at, close, excused in order:
        if close > 0 and (excused or not over_given(order, at, close)):
            again = at in kept and form(kept[at]) == form(close)
            days[at] = Day(at, close, excused, again)
    pound = (POUND.venue, POUND.symbol, DAILY)
    rates = {at: Decimal(c) for at, c in held.execute(CLOSES_HELD, (*pound, *ends, *pound))}
    return apart([days[at] for at in sorted(days)], rates)


def judged(
    held: sqlite3.Connection,
    line: Line,
    key: tuple[str, ...],
    at: int,
    bar: Bar,
    source: Source,
    given: frozenset[int],
    order: Written,
    row: tuple[Any, ...] | None,
    dollars: frozenset[int],
) -> tuple[str, bool]:
    """A daily bar's refusal named by line and day ("" when it is kept), and whether it is a
    doubted re-answer: never one a day given beside it agrees with, for then a whole stretch
    stands off the store and either may be wrong. A recorded split, move or change of quote is
    not judged. `given` and `order` are the write's own days; `row` the held day's, if any;
    `dollars` the write's days `in_dollars`: one that repeats a withdrawn day is noted, no fault."""
    if bar.day in {d for d, _ in line.splits} | {d for d, _ in line.real_moves} | line.requoted:
        return "", False
    why = refusal(held, line, key, at, bar, source, given)
    if not why and over_given(order, at, bar.close):
        why = "in another unit from the days given beside it"
    if not why and at in dollars:
        why = "in dollars, or in doubt: the days given with it stand off by the pound's own rate"
        told = f"{line.symbol} on {line.venue}: {bar.day} from {source.value} is {why}: not kept"
        return told, row is not None and form(Decimal(row[4])) == form(bar.close)
    double = not why and about_double(held, line, key, at, bar.close, source, order)
    if double:
        why = "about double, or half, both the days held either side"
    if not why:
        return "", False
    told = f"{line.symbol} on {line.venue}: {bar.day} from {source.value} is {why}: not kept"
    if double:  # a re-answer of a day held soundly is noted, no fault
        sound = row is not None and not about_double(
            held, line, key, at, Decimal(row[4]), source, ()
        )
        return told, sound
    alone = len(order) == 1 or over_given(order, at, bar.close)
    return told, source is Source.ARCHIVE and alone and _reanswered(held, key, at, bar.close, row)


def _reanswered(
    held: sqlite3.Connection,
    key: tuple[str, ...],
    at: int,
    close: Decimal,
    row: tuple[Any, ...] | None,
) -> bool:
    """Is the close in another unit from the day's held one, and that one in the unit of every
    day held beside it? With no day held, or none beside it, it cannot be told: False."""
    if row is None or _alike(close, Decimal(row[4])):
        return False
    rows = [
        held.execute(NEIGHBOUR.format(*side), (*key, at, *key)).fetchone()
        for side in (("<", "DESC"), (">", "ASC"))
    ]
    near = [Decimal(r[0]) for r in rows if r]
    return bool(near) and all(_alike(Decimal(row[4]), close) for close in near)


def _alike(close: Decimal, other: Decimal) -> bool:
    """Are two closes in one unit: neither over LEAP times the other?"""
    return other / LEAP <= close <= other * LEAP


def tell(astray: Sequence[str], doubted: Sequence[str]) -> None:
    """A round's refused days, told: the doubted re-answers as notes, the others as faults."""
    for note in doubted:
        sys.stderr.write(f"doubted re-answer: {note}\n")
    for note in astray:
        sys.stderr.write(f"FAULT {note}\n")
