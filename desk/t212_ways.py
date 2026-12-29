"""t212_ways - HIS WAY OF MOVING A STOP BESIDE ONE THAT ONLY TRAILS (RB-1148), on years of daily
prices. A day's stop is asked before its take-profits, a day opening under the stop sells at the
open, a stop worked out on a close counts from the next day, and what is left at the last bar is
sold at its close. No cost is taken. It only tells: no broker, account or message is asked."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterable, Sequence
from decimal import Decimal
from statistics import mean, median
from typing import NamedTuple

from desk.lines import Line
from desk.store import Bar
from desk.t212_track import RECENT, WINDOW, stop_for

BUY_GAP = 20  #: a pretended holding is bought at every twentieth close
STOP_BARS = max(RECENT, WINDOW + 1)  #: the bars the agreed stop is read from


class Gains(NamedTuple):
    """One pretended holding's gain in R under each way, before any cost."""

    agreed: Decimal
    trailing: Decimal


def _stop(line: Line, seen: Sequence[Bar], at: int) -> Decimal | None:
    """The agreed stop on the close of bar `at`; None where it cannot be worked out."""
    try:
        return stop_for(line, seen[max(at + 1 - STOP_BARS, 0) : at + 1])[0]
    except ValueError:  # reason: too few bars, or a stop at or under nothing: no stop that day
        return None


def followed(line: Line, seen: Sequence[Bar], at: int) -> Gains | None:
    """A holding bought at the close of bar `at`, one R that price less its stop, followed both
    ways; None, no holding, where no agreed stop is under that price or no day follows."""
    paid, first = seen[at].close, _stop(line, seen, at)
    if first is None or first >= paid or at + 1 >= len(seen):
        return None
    r, ways = paid - first, []
    for thirds in (3, 0):  #: how many of its thirds the way sells at a take-profit
        stop, got, sold, end = first, Decimal(0), 0, seen[-1].close
        for i in range(at + 1, len(seen)):
            if sold == 3 or seen[i].low <= stop:
                end = min(seen[i].open, stop)
                break
            while sold < thirds and seen[i].high >= paid + (sold + 1) * r:
                stop = max(stop, paid + sold * r)
                sold += 1
                got += sold * r
            stop = max(stop, _stop(line, seen, i) or stop)
        ways.append((got + (3 - sold) * (end - paid)) / (3 * r))
    return Gains(*ways)


def compared(lines: Iterable[Line], daily: Callable[[Line], Sequence[Bar]]) -> str:
    """Both ways over every line's holdings, in words, the middle holding beside each mean, for a
    few holdings of a tiny R can move a mean; a line not read or with none to follow is named."""
    every, used, out = list[Gains](), 0, list[str]()
    for line in lines:
        try:
            seen = daily(line)
        except (LookupError, OSError, ValueError, sqlite3.Error) as err:  # reason: named below
            out.append(f"{line.symbol} (not read: {err})")
            continue
        starts = range(STOP_BARS - 1, len(seen), BUY_GAP)
        held = [g for at in starts if (g := followed(line, seen, at))]
        every, used = every + held, used + bool(held)
        if not held:
            out.append(f"{line.symbol} ({len(seen)} daily prices, no holding to follow)")
    said = f"STOPS COMPARED, before any cost: {len(every):,} holdings on {used} lines\n"
    for name, gains in zip(Gains._fields, zip(*every, strict=True), strict=False):
        said += f"  {name} way: mean {mean(gains):+.3f} R; middle holding {median(gains):+.3f} R\n"
    said += "  Where the mean and the middle holding disagree, neither way is shown better.\n"
    return said + (f"Left out: {', '.join(out)}\n" if out else "")
