"""The one judge of a dollar day on entry (RB-919): a pound fund's day that stands from the days
held either side by that day's pound rate is refused, whatever source those days came from. A
geared fund can truly move that far, so only its day with no trade is judged."""

from __future__ import annotations

import sqlite3
from decimal import Decimal

from desk.lines import POUND, Line
from desk.spans import DAILY
from desk.store import Bar
from desk.store_parts import FX_STEP, same_as_pound

#: The close held on one day of one line (the pound's rate, or a day already held).
DAY_CLOSE = "SELECT close FROM bar WHERE venue = ? AND symbol = ? AND span = ? AND at = ?"


def by_the_pound(
    held: sqlite3.Connection, line: Line, at: int, bar: Bar, near: list[Decimal]
) -> str:
    """Why a pound line's day is a dollar day, or "": it stands from every close held
    beside it (`near`) by the pound's stored rate that day, up or down. A geared fund's traded day,
    another currency, a day with no neighbour or no stored rate is not judged."""
    if not near or line.currency != "GBP" or (line.leverage != 1 and bar.volume):
        return ""
    got = held.execute(DAY_CLOSE, (POUND.venue, POUND.symbol, DAILY, at)).fetchone()
    if got and all(same_as_pound(bar.close / close, Decimal(got[0]), FX_STEP) for close in near):
        return f"in dollars: the days held beside it moved by the pound's own rate, {got[0]}"
    return ""
