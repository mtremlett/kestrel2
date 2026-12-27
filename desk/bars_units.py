"""What the one writer asks of a daily bar against the days held beside it: is it in another
unit, or does it stand from them by the pound's own rate (a dollar day among a pound fund's)."""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping, Sequence
from decimal import Decimal
from statistics import median_low

from desk.bars_schema import Source
from desk.lines import POUND, Line
from desk.spans import DAILY, Timed
from desk.store import FAR, Bar, Refused
from desk.store_parts import FX_STEP, same_as_pound

#: A day's close over this many times, or under its share, of a day held beside it is refused.
LEAP = Decimal(3)
#: The nearest day held, not withdrawn, before a day or after it ({}: < DESC, > ASC).
NEIGHBOUR = (
    "SELECT close, source FROM bar WHERE venue = ? AND symbol = ? AND span = ? AND at {} ? AND at"
    " NOT IN (SELECT at FROM withdrawn WHERE venue = ? AND symbol = ? AND span = ?)"
    " ORDER BY at {} LIMIT 1"
)
#: The close held on one day of one line (the pound's rate, or a day already held).
DAY_CLOSE = "SELECT close FROM bar WHERE venue = ? AND symbol = ? AND span = ? AND at = ?"


def refusal(
    held: sqlite3.Connection, line: Line, key: tuple[str, ...], at: int, bar: Bar, source: Source
) -> str:
    """Why a daily bar is not kept, or "" when it is. A day with no neighbour held is not judged.
    By the pound's rate is judged only against the broker's days, on a plain pound line. An
    archive day the old desk lacks, its days held on both sides, is another price basis: refused;
    an archive day replacing one of the old desk's own is not in a hole."""
    rows = [
        held.execute(NEIGHBOUR.format(*side), (*key, at, *key)).fetchone()
        for side in (("<", "DESC"), (">", "ASC"))
    ]
    near: list[tuple[Decimal, str]] = [(Decimal(row[0]), row[1]) for row in rows if row]
    if (
        source in (Source.ARCHIVE, Source.BACKFILL)
        and len(near) == 2
        and all(src.startswith("old desk") for _, src in near)
        and held.execute(DAY_CLOSE, (*key, at)).fetchone() is None
    ):
        return "in a hole among the old desk's days, whose closes are on another price basis"
    if near and all(not close / LEAP <= bar.close <= close * LEAP for close, _ in near):
        return "in another unit from the days held either side"
    if not near or line.currency != "GBP" or line.leverage != 1:
        return ""
    got = held.execute(DAY_CLOSE, (POUND.venue, POUND.symbol, DAILY, at)).fetchone()
    rate = Decimal(got[0]) if got else None
    if rate and all(
        source == Source.IBKR.value and same_as_pound(bar.close / close, rate, FX_STEP)
        for close, source in near
    ):
        return "the days held beside it moved by the pound's own rate"
    return ""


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
