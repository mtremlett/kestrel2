"""The held dollar days one write outnumbers (RB-919), split from desk/bars.py: a pound fund whose
first write came in dollars refuses every true pound day after it. Where the days one write gives
agree among themselves and outnumber the held days standing apart from them by the pound's rate,
those held days are withdrawn and named, never deleted or repriced. Anything else is judged as now:
a broker's day, a geared or other-currency line, a recorded split, move or change of quote, a held
stretch too long for the judge to read as one, and no pound rate to judge by."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from desk.bars_form import Key, marked
from desk.bars_pound import BETWEEN, Day, apart
from desk.bars_schema import Source
from desk.lines import POUND, Line
from desk.spans import DAILY
from desk.store_parts import BLIP

#: The nearest held days, not withdrawn, before a day or after it ({}: < DESC, > ASC).
NEAREST = (
    "SELECT at, close, source FROM bar WHERE venue = ? AND symbol = ? AND span = ? AND at {} ?"
    " AND at NOT IN (SELECT at FROM withdrawn WHERE venue = ? AND symbol = ? AND span = ?)"
    " ORDER BY at {} LIMIT ?"
)
#: The held days, not withdrawn, strictly between two days: those a write's span covers.
INSIDE = (
    "SELECT at, close, source FROM bar WHERE venue = ? AND symbol = ? AND span = ?"
    " AND at > ? AND at < ?"
    " AND at NOT IN (SELECT at FROM withdrawn WHERE venue = ? AND symbol = ? AND span = ?)"
)
#: The sources that are the broker's own: a day of theirs is never outnumbered.
BROKER_DAYS = frozenset({Source.IBKR, Source.IBKR_STORE, Source.IBKR_DAILY})


def _held_near(
    held: sqlite3.Connection, key: Key, given: Sequence[tuple[int, Decimal, bool]]
) -> dict[int, tuple[Decimal, Source]]:
    """The held days, none withdrawn, that a write's days are judged against: the nearest few
    either side, and every one between its first and last day; a day the write gives is not one."""
    first, last = given[0][0], given[-1][0]
    given_at = {at for at, _, _ in given}
    near = [
        *held.execute(NEAREST.format("<", "DESC"), (*key, first, *key, BLIP + 1)),
        *held.execute(NEAREST.format(">", "ASC"), (*key, last, *key, BLIP + 1)),
        *held.execute(INSIDE, (*key, first, last, *key)),
    ]
    return {
        at: (Decimal(c), Source(s)) for at, c, s in near if Decimal(c) > 0 and at not in given_at
    }


def outnumbered(
    held: sqlite3.Connection,
    line: Line,
    key: Key,
    source: Source,
    given: Sequence[tuple[int, Decimal, bool]],
) -> dict[int, str]:
    """The held days, none the broker's and each the dearer (dollars: a pound buys more than one,
    so count alone never picks the side), that stand apart from the days one write gives (`given`,
    in day order, each day's close as kept and whether it is on record) by the pound's rate and
    are outnumbered by them, as {day ordinal: why}. Empty when nothing is outnumbered, or when the
    days cannot be told apart: then the write is judged as it was before."""
    if not given or source in BROKER_DAYS or line.currency != "GBP" or line.leverage != 1:
        return {}
    known = {d for d, _ in line.splits} | {d for d, _ in line.real_moves} | line.requoted
    if any(excused for _, _, excused in given):
        return {}
    stored = _held_near(held, key, given)
    if any(date.fromordinal(at) in known for at in stored):
        return {}
    held_days = [Day(at, close, False, False) for at, (close, _) in stored.items()]
    gives = [Day(at, close, False, False) for at, close, _ in given if close > 0]
    if not gives or not held_days:
        return {}
    pound = (POUND.venue, POUND.symbol, DAILY)
    ats = [day.at for day in (*held_days, *gives)]
    span = min(ats), max(ats)
    rates = {at: Decimal(c) for at, c in held.execute(BETWEEN, (*pound, *pound, *span))}
    out = apart(sorted([*held_days, *gives], key=lambda day: day.at), rates)
    standing = [day for day in held_days if day.at in out]
    given_days = {day.at for day in gives}
    if not standing or out & given_days or len(gives) <= len(standing):
        return {}
    if any(d.close <= min(gives, key=lambda g: abs(g.at - d.at)).close for d in standing):
        return {}
    if any(stored[day.at][1] in BROKER_DAYS for day in standing):
        return {}
    return {
        day.at: (
            f"{line.symbol} on {line.venue}: {date.fromordinal(day.at)} from"
            f" {stored[day.at][1].value} is in dollars, outnumbered by the {len(gives)} pound"
            " days given beside it: withdrawn, still stored"
        )
        for day in standing
    }


def withdraw(
    held: sqlite3.Connection,
    line: Line,
    key: Key,
    source: Source,
    given: Sequence[tuple[int, Decimal, bool]],
) -> list[str]:
    """Withdraw, in the round the write is in, the held days `outnumbered` names: their rows kept,
    marked, and each named as a fault by its line and day. Nothing is withdrawn otherwise."""
    gone = outnumbered(held, line, key, source, given)
    marked(held, key, set(), set(gone))
    return list(gone.values())
