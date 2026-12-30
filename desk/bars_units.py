"""What the one writer asks of a daily bar against the days held beside it: is it in another
unit, or does it stand from them by the pound's own rate (a dollar day among a pound fund's)."""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping, Sequence
from decimal import Decimal
from statistics import median_low

from desk.bars_pound import DAY_CLOSE, by_the_pound
from desk.bars_schema import Source
from desk.lines import Line
from desk.spans import Timed
from desk.store import FAR, Bar, Refused

#: A day's close over this many times, or under its share, of a day held beside it is refused.
LEAP = Decimal(3)
#: A free day this far off both days either side, which agree within AGREE, is not kept.
DOUBLE, AGREE = Decimal("1.8"), Decimal("1.25")
#: The nearest day held, not withdrawn, before a day or after it ({}: < DESC, > ASC).
NEIGHBOUR = (
    "SELECT close, source, at FROM bar WHERE venue = ? AND symbol = ? AND span = ?"
    " AND at {} ? AND at"
    " NOT IN (SELECT at FROM withdrawn WHERE venue = ? AND symbol = ? AND span = ?)"
    " ORDER BY at {} LIMIT 1"
)


def refusal(
    held: sqlite3.Connection,
    line: Line,
    key: tuple[str, ...],
    at: int,
    bar: Bar,
    source: Source,
    given: frozenset[int] = frozenset(),
) -> str:
    """Why a daily bar is not kept, or "" when it is. A day with no neighbour held is not judged.
    By the pound's rate is judged in `desk.bars_pound`. An archive day the old desk lacks, its
    days held on both sides, is another price basis: refused; one replacing the old desk's own is
    not in a hole. A neighbour given anew (`given`) is no day to judge the pound's rate by."""
    rows = [
        held.execute(NEIGHBOUR.format(*side), (*key, at, *key)).fetchone()
        for side in (("<", "DESC"), (">", "ASC"))
    ]
    near: list[tuple[Decimal, str]] = [(Decimal(row[0]), row[1]) for row in rows if row]
    stands = [Decimal(row[0]) for row in rows if row and row[2] not in given]
    free = source in (Source.ARCHIVE, Source.BACKFILL)
    if (
        free
        and len(near) == 2
        and all(src.startswith("old desk") for _, src in near)
        and held.execute(DAY_CLOSE, (*key, at)).fetchone() is None
    ):
        return "in a hole among the old desk's days, whose closes are on another price basis"
    if near and all(not close / LEAP <= bar.close <= close * LEAP for close, _ in near):
        return "in another unit from the days held either side"
    if free and len(near) == 2 and line.leverage == 1:
        low, high = sorted(close for close, _ in near)
        if high <= low * AGREE and not low / DOUBLE < bar.close < high * DOUBLE:
            return "about double or half the days held either side, which agree"
    return by_the_pound(held, line, at, bar, stands)


def alone(
    answers: Mapping[Line, Sequence[Timed] | Refused],
) -> tuple[dict[Line, list[Timed]], list[str]]:
    """Each answered line's minutes within a hundredfold of its middle close (a refused line's:
    none), and each other minute named: pence among pounds is no price of the line."""
    kept: dict[Line, list[Timed]] = {}
    named: list[str] = []
    for line, answer in answers.items():
        got = [] if isinstance(answer, Refused) else list(answer)
        middle = median_low([b.close for b in got] or [Decimal(1)])
        kept[line] = [b for b in got if middle / FAR < b.low and b.high < middle * FAR]
        named += [
            f"{line.symbol}: {b.start:%H:%M} is a hundredfold off its line"
            for b in got
            if b not in kept[line]
        ]
    return kept, named
