"""store_withdraw - the days held in another unit, taken out of what is read (RB-854)."""

from __future__ import annotations

import sys
from collections.abc import Iterable, Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path
from statistics import median

from desk import bars, history
from desk.lines import Line
from desk.store import Bar

UNIT_GAP = Decimal(3)  #: a close over this many times, or under its Nth part, is in another unit
NEAR_GAP = Decimal("1.8")  #: about double, or half, both its neighbours
NEAR_SIDES = Decimal("1.25")  #: the neighbours of such a day agree within a quarter
SHORT_RUN = 5  #: the longest run of such days


def off(close: Decimal, near: Iterable[Decimal], gap: Decimal = UNIT_GAP) -> bool:
    """Whether a close is `gap` times or more, or at most its Nth part, of all `near`."""
    near = list(near)
    return bool(near) and (close >= gap * max(near) or close * gap <= min(near))


def levels_of(bars_read: Sequence[Bar], gap: Decimal) -> list[Sequence[Bar]]:
    """The days cut wherever a close is `gap` off the day before it."""
    at_ = range(1, len(bars_read))
    cuts = [at for at in at_ if off(bars_read[at].close, [bars_read[at - 1].close], gap)]
    return [bars_read[a:b] for a, b in zip([0, *cuts], [*cuts, len(bars_read)], strict=True)]


def returns(levels: Sequence[Sequence[Bar]], at: int, gap: Decimal) -> bool:
    """Whether a level stands off days either side of it that are in one unit."""
    if not 0 < at < len(levels) - 1:
        return False
    before, after = levels[at - 1][-1].close, levels[at + 1][0].close
    return not off(after, [before], gap) and all(
        off(b.close, [before, after], gap) for b in levels[at]
    )


def strays(
    bars_read: Sequence[Bar],
    first: date,
    last: date,
    known: set[date] | None = None,
    gap: Decimal = UNIT_GAP,
    agree: Decimal = UNIT_GAP,
    short: int | None = None,
) -> list[tuple[Decimal, Sequence[Bar]]]:
    """Each run of days from first to last in another unit, with its factor to the days around:
    off `gap` from both sides that agree within `agree`, at most `short` days long. The days in
    `known` (moved or split) are never named, nor is a run whose next day is one of them."""
    levels = levels_of(bars_read, gap)
    short = len(bars_read) if short is None else short
    found: list[tuple[Decimal, Sequence[Bar]]] = []
    start = 1
    while start < len(levels):
        end = start
        while returns(levels, end, gap):
            end += 1
        if end > start:
            sides = [levels[start - 1][-1].close, levels[end][0].close]
            runs = [r for r in levels[start:end] if all(off(b.close, sides, gap) for b in r)]
            sound = len(levels[start - 1]) + len(levels[end])
            if max(sides) <= agree * min(sides) and sum(map(len, runs)) < sound:
                found += [
                    (median(b.close for b in run) / median(sides), run)
                    for run in runs
                    if first <= run[0].day and run[-1].day <= last and len(run) <= short
                    if not (known or set()) & {*(b.day for b in run), levels[end][0].day}
                ]
        start = end + 1
    return found


def lone_opening(
    bars_read: Sequence[Bar], first: date, last: date, known: set[date]
) -> list[tuple[Decimal, Sequence[Bar]]]:
    """A line's single first day of history, from first to last, in another unit from every day
    after it: SHORT_RUN or more of one unit follow it, and no split or move is `known` there."""
    levels = levels_of(bars_read, UNIT_GAP)
    if len(levels) < 2 or len(levels[0]) != 1 or len(levels[1]) < SHORT_RUN:
        return []
    opening, after = levels[0][0], levels[1][0]
    if not first <= opening.day <= last or after.day in known:
        return []
    if not all(off(opening.close, [level[0].close]) for level in levels[1:]):
        return []
    return [(opening.close / after.close, levels[0])]


def withdraw(store: Path, line: Line, first: date, last: date, write: bool) -> int:
    """Tell each stretch in another unit with its factor and days; written, its rows are kept."""
    try:
        days = bars.daily(store, line)
        known = {d for d, _ in [*line.splits, *line.real_moves]} | line.requoted
        found = [*lone_opening(days, first, last, known), *strays(days, first, last)]
        found = found or strays(days, first, last, known, NEAR_GAP, NEAR_SIDES, SHORT_RUN)
        if not found:
            sys.stderr.write(
                f"NOT REPAIRED: {line.symbol}: no stretch from {first} to {last} stands in another"
                " unit, or about double, from the days either side: nothing withdrawn\n"
            )
            return 1
        if write:
            with bars.writing(store, bars.Source.IBKR) as round_:
                round_.daily(line, [], withdrawn=[bar.day for _, run in found for bar in run])
    except (ValueError, OSError, history.Busy) as err:
        sys.stderr.write(f"NOT REPAIRED: {err}\n")
        return 1
    verb = "WITHDRAWN" if write else "WOULD WITHDRAW"
    for factor, run in found:
        sys.stdout.write(f"FACTOR {line.symbol}: x{factor:.3f} of the days either side\n")
        for bar in run:
            sys.stdout.write(f"{verb} {line.symbol} {bar.day}: {bar.close}\n")
    return 0
