"""store_withdraw - the days of a line's daily bars held in another unit, taken out of what is read
(RB-854): the part the repair command calls, so the command grows no further for it. Asking a
source is not its work; it tells the stretches and, written, withdraws their days, the rows kept."""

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


def off(close: Decimal, near: Iterable[Decimal]) -> bool:
    """Whether a close stands over UNIT_GAP times, or under its Nth part, of every close in
    `near`; false when `near` is empty."""
    near = list(near)
    high = bool(near) and all(close > UNIT_GAP * n for n in near)
    return high or (bool(near) and all(close * UNIT_GAP < n for n in near))


def levels_of(bars_read: Sequence[Bar]) -> list[Sequence[Bar]]:
    """The days cut wherever a close is in another unit than the day before it."""
    cuts = [
        at for at in range(1, len(bars_read)) if off(bars_read[at].close, [bars_read[at - 1].close])
    ]
    return [bars_read[a:b] for a, b in zip([0, *cuts], [*cuts, len(bars_read)], strict=True)]


def returns(levels: Sequence[Sequence[Bar]], at: int) -> bool:
    """Whether a level stands off days either side of it that are in one unit."""
    if not 0 < at < len(levels) - 1:
        return False
    before, after = levels[at - 1][-1].close, levels[at + 1][0].close
    return not off(after, [before]) and all(off(b.close, [before, after]) for b in levels[at])


def strays(
    bars_read: Sequence[Bar], first: date, last: date
) -> list[tuple[Decimal, Sequence[Bar]]]:
    """Each run of days from first to last in another unit, with the factor it stands from the
    days around it. Levels that come and go together are judged by the days outside them all:
    none unless those agree and outnumber the strays. A level that never comes back is no run."""
    levels = levels_of(bars_read)
    found: list[tuple[Decimal, Sequence[Bar]]] = []
    start = 1
    while start < len(levels):
        end = start
        while returns(levels, end):
            end += 1
        if end > start:
            sides = [levels[start - 1][-1].close, levels[end][0].close]
            runs = [r for r in levels[start:end] if all(off(b.close, sides) for b in r)]
            sound = len(levels[start - 1]) + len(levels[end])
            if not off(sides[1], sides[:1]) and sum(map(len, runs)) < sound:
                found += [
                    (median(b.close for b in run) / median(sides), run)
                    for run in runs
                    if first <= run[0].day and run[-1].day <= last
                ]
        start = end + 1
    return found


def withdraw(store: Path, line: Line, first: date, last: date, write: bool) -> int:
    """Each stretch in another unit told with its factor and days, and only if `write` read by
    nothing from then on, its rows kept; no source is asked. 1 when there is none."""
    try:
        found = strays(bars.daily(store, line), first, last)
        if not found:
            sys.stderr.write(
                f"NOT REPAIRED: {line.symbol}: no stretch from {first} to {last} stands in another"
                " unit from a day before it and a day after it: nothing withdrawn\n"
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
