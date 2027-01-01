"""The one writer's dollar days (RB-919): the days one write gives that stand from one another, and
from the days held among and beside them, by the pound's stored rate. Split from desk/bars.py; the
judging itself is `desk.bars_pound.apart`, and a plain pound line's days only are asked."""

from __future__ import annotations

import sqlite3
from datetime import date
from decimal import Decimal

from desk.bars_form import form
from desk.bars_parts import Written, over_given
from desk.bars_pound import CLOSES_HELD, Day, apart
from desk.bars_schema import Source
from desk.bars_units import NEIGHBOUR
from desk.lines import POUND, Line
from desk.spans import DAILY


def days_in_dollars(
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
