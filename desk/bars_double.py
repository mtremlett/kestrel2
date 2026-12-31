"""The one judge of a free archive day of about double, or half, both its neighbours (RB-523): held
days either side that agree leave no room for it, short of a split or move on record."""

from __future__ import annotations

import sqlite3
from bisect import bisect_left
from collections.abc import Sequence
from decimal import Decimal

from desk.bars_schema import Source
from desk.bars_units import NEIGHBOUR
from desk.lines import Line

#: A day this many times both days held either side, or that share under them, is not their price.
DOUBLE = Decimal("1.8")
#: The two days held either side agree when neither is over this many times the other.
AGREED = Decimal("1.25")


def about_double(
    held: sqlite3.Connection,
    line: Line,
    key: tuple[str, ...],
    at: int,
    close: Decimal,
    source: Source,
    order: Sequence[tuple[int, Decimal, bool]],
) -> bool:
    """Is this an archive day of a line not geared that stands about double, or half, both days
    held either side, which agree? Never when a day given beside it in the same write (`order`)
    is near it: then a whole stretch moved. With a side not held it cannot be told: False."""
    if source is not Source.ARCHIVE or abs(line.leverage) != 1:
        return False
    rows = [
        held.execute(NEIGHBOUR.format(*side), (*key, at, *key)).fetchone()
        for side in (("<", "DESC"), (">", "ASC"))
    ]
    near = [Decimal(row[0]) for row in rows if row]
    if len(near) < 2 or max(near) > min(near) * AGREED:
        return False
    i = bisect_left(order, (at,))
    beside = [c for day, c, _ in order[max(i - 1, 0) : i + 2] if day != at]
    return all(_far(close, c) for c in (*near, *beside))


def _far(close: Decimal, other: Decimal) -> bool:
    return close >= other * DOUBLE or close * DOUBLE <= other
