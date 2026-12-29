"""t212_ways - HIS WAY OF MOVING A STOP BESIDE ONE THAT ONLY TRAILS (RB-1148), on years of daily
prices. A pretended holding is bought at every twentieth close, one R its price less the agreed
stop of that day, and followed both ways a day at a time: the stop is asked before a take-profit, a
day opening under it sells at the open, a stop worked out on a close counts from the next day and
what is left at the last bar is sold at its close. A take-profit is sold at its level even where
the day opens above it. No cost is taken. It only tells: no broker, account or message is asked."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from statistics import median

from desk.lines import Line
from desk.store import Bar
from desk.t212_track import RECENT, WINDOW, stop_for

EVERY = 20  #: a pretended holding is bought at every twentieth close
SEEN = max(RECENT, WINDOW + 1)  #: the bars the agreed stop is read from
THIRD = Decimal(1) / 3


@dataclass(frozen=True)
class Gains:
    """One pretended holding's gain in R under each way, before any cost."""

    agreed: Decimal
    trailing: Decimal


def _stop(line: Line, seen: Sequence[Bar], at: int) -> Decimal | None:
    """The agreed stop on the close of bar `at`; None where it cannot be worked out."""
    try:
        return stop_for(line, seen[max(at + 1 - SEEN, 0) : at + 1])[0]
    except ValueError:  # reason: too few bars, or a stop at or under nothing: no stop that day
        return None


def followed(line: Line, seen: Sequence[Bar], at: int) -> Gains | None:
    """A holding bought at the close of bar `at`, followed both ways; None, no holding, where no
    agreed stop is under that price or no day follows."""
    paid, first = seen[at].close, _stop(line, seen, at)
    if first is None or first >= paid or at + 1 >= len(seen):
        return None
    r = paid - first
    ways = []
    for takes in (True, False):
        stop, left, got, sold = first, Decimal(1), Decimal(0), 0
        for i in range(at + 1, len(seen)):
            day = seen[i]
            if day.low <= stop:
                got, left = got + left * (min(day.open, stop) - paid), Decimal(0)
                break
            while takes and sold < 3 and day.high >= paid + (sold + 1) * r:
                part = THIRD if sold < 2 else left
                got, left = got + part * (sold + 1) * r, left - part
                stop = max(stop, paid + sold * r)
                sold += 1
            if not left:
                break
            stop = max(stop, _stop(line, seen, i) or stop)
        ways.append((got + left * (seen[-1].close - paid)) / r)
    return Gains(*ways)


def _way(gains: Sequence[Decimal]) -> str:
    """A way's mean gain; beside it what a few holdings of a tiny R cannot move: the middle one,
    and the mean without the best and worst hundredth."""
    cut = len(gains) // 100
    inner = sorted(gains)[cut : len(gains) - cut]
    return (
        f"mean {sum(gains) / len(gains):+.3f} R; middle holding {median(gains):+.3f} R; without"
        f" the best and worst 1% {sum(inner) / len(inner):+.3f} R"
    )


def compared(lines: Iterable[Line], daily: Callable[[Line], Sequence[Bar]]) -> str:
    """Both ways over every line's holdings, in words; a line with too few prices, or whose prices
    could not be read, is named and left out."""
    every: list[Gains] = []
    used, out = 0, list[str]()
    for line in lines:
        try:
            seen = daily(line)
        except (LookupError, OSError, ValueError, sqlite3.Error) as err:  # reason: named below
            out.append(f"{line.symbol} (not read: {err})")
            continue
        made = [followed(line, seen, at) for at in range(SEEN - 1, len(seen) - 1, EVERY)]
        held = [one for one in made if one is not None]
        if not held:
            out.append(f"{line.symbol} ({len(seen)} daily prices, no holding to follow)")
        every += held
        used += bool(held)
    left = f"Left out: {', '.join(out)}\n" if out else ""
    if not every:
        return f"STOPS COMPARED: nothing could be compared\n{left}"
    return (
        f"STOPS COMPARED, before any cost, {len(every):,} holdings on {used} line"
        f"{'s' * (used != 1)}, gain a holding:\n"
        f"  agreed way: {_way([g.agreed for g in every])}\n"
        f"  trailing way: {_way([g.trailing for g in every])}\n"
        "  Agreed sells thirds at one, two and three R, lifting the stop; trailing sells nothing"
        f" until its stop. Where the three figures disagree, neither is shown better.\n{left}"
    )
