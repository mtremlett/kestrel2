"""The one judge of a dollar day on entry (RB-919): a pound fund's day that stands from the days
held either side by that day's pound rate is refused, whatever source those days came from. A
geared fund can truly move that far, so only its day with no trade is judged. The days one write
gives are judged against one another too (`in_dollars`): its first days have none beside."""

from __future__ import annotations

import sqlite3
from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal
from itertools import groupby
from typing import NamedTuple

from desk.bars_schema import Source
from desk.lines import POUND, Line
from desk.spans import DAILY
from desk.store import Bar
from desk.store_parts import BLIP, FX_STEP, same_as_pound

#: The close held on one day of one line (the pound's rate, or a day already held).
DAY_CLOSE = "SELECT close FROM bar WHERE venue = ? AND symbol = ? AND span = ? AND at = ?"
#: The days of one line no mark has withdrawn: the nearest one past a day, and their closes.
STANDING = (
    " FROM bar WHERE venue = ? AND symbol = ? AND span = ? AND at NOT IN"
    " (SELECT at FROM withdrawn WHERE venue = ? AND symbol = ? AND span = ?)"
)
BEYOND = "SELECT {}(at)" + STANDING + " AND at {} ?"
BETWEEN = "SELECT at, close" + STANDING + " AND at BETWEEN ? AND ?"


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


class Day(NamedTuple):
    """One day of a line as a write finds it: given by the write, or held beside what it gives."""

    at: int
    close: Decimal
    excused: bool  #: a split, real move or change of quote on record: no step is read into it
    held: bool  #: the store's own already, at this close: it shows the unit and is not judged


def apart(days: Sequence[Day], rates: Mapping[int, Decimal]) -> frozenset[int]:
    """The given days that stand from the rest by the pound's rate of the day the price stepped.
    A run of over BLIP days, or one with a held day, shows the line's unit: a shorter run beside
    it in the other unit is apart. With none to show it the unit is that of the more days, and
    where as many stand in each, every day is in doubt. A longer run is never apart: one step
    with years either side is as like a real fall (ADM, 14 July 2022) as a change of currency."""
    spells: list[list[tuple[int, Day]]] = []  #: each from an excused day on, its days by level
    for i, day in enumerate(days):
        if i == 0 or day.excused:
            spells.append([(0, day)])
            continue
        ratio, level = day.close / days[i - 1].close, spells[-1][-1][0]
        if same_as_pound(ratio, rates.get(day.at), FX_STEP):
            level += 1 if ratio > 1 else -1
        spells[-1].append((level, day))
    return frozenset(at for spell in spells for at in _astray(spell))


def _astray(spell: Sequence[tuple[int, Day]]) -> list[int]:
    """The given days of one spell that are in another unit than its own, or in doubt."""
    runs = [(n, [day for _, day in run]) for n, run in groupby(spell, key=lambda one: one[0])]
    if len(runs) == 1:
        return []
    shows = [len(run) > BLIP or any(day.held for day in run) for _, run in runs]
    (most, count), (_, second) = Counter(level for level, _ in spell).most_common(2)
    found: list[int] = []
    for i, (level, run) in enumerate(runs):
        before = [runs[j][0] for j in range(i) if shows[j]][-1:]
        after = [runs[j][0] for j in range(i + 1, len(runs)) if shows[j]][:1]
        units = before + after or ([most] if count > second else [])
        if not shows[i] and level not in units:
            found += [day.at for day in run]
    return found


def in_dollars(
    held: sqlite3.Connection,
    line: Line,
    key: tuple[str, ...],
    source: Source,
    given: Sequence[tuple[int, Decimal, bool]],
) -> frozenset[int]:
    """The days of one write (`given`, in day order: each day, its close as kept, whether it is on
    record) that stand from its others, and from those held among and next to them, by the pound's
    rate (`apart`): a plain pound line's, never the broker's. A day with no stored rate shows no
    step."""
    broker = source in (Source.IBKR, Source.IBKR_STORE, Source.IBKR_DAILY)
    if not given or broker or line.currency != "GBP" or line.leverage != 1:
        return frozenset()
    ends = [given[0][0], given[-1][0]]
    for n, (pick, side) in enumerate((("MAX", "<"), ("MIN", ">"))):
        (at,) = held.execute(BEYOND.format(pick, side), (*key, *key, ends[n])).fetchone()
        ends[n] = ends[n] if at is None else at
    kept = {at: Decimal(c) for at, c in held.execute(BETWEEN, (*key, *key, *ends))}
    known = {d for d, _ in line.splits} | {d for d, _ in line.real_moves} | line.requoted
    days = {
        at: Day(at, close, date.fromordinal(at) in known, True)
        for at, close in kept.items()
        if close > 0
    }
    for at, close, excused in given:
        if close > 0:
            days[at] = Day(at, close, excused, kept.get(at) == close)
    pound = (POUND.venue, POUND.symbol, DAILY)
    rates = {at: Decimal(c) for at, c in held.execute(BETWEEN, (*pound, *pound, *ends))}
    return apart([days[at] for at in sorted(days)], rates)
