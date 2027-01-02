"""The hourly table's rows for a price change one database took and another never did: a
recorded split still standing in the daily bars, a recorded move not held at its price, and
the short database's five-minute prices far off the long one's daily price, recorded or not."""

from __future__ import annotations

from bisect import bisect_left
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from desk import backfill, bars
from desk.lines import Line

FAR_OFF = Decimal("1.25")  #: two closes of one day more than five quarters apart are not one price


def untaken(db: str, path: Path, lines: list[Line]) -> str:
    """One table row: recorded splits whose held close still jumps by the split's own factor,
    within a fifth; a factor near one is not judged, a day's own move looks alike; goal none."""
    odd = []
    for line in lines:
        held = sorted(backfill._held(path, line), key=lambda b: b.day)
        for day, factor in sorted(line.splits):
            at = bisect_left(held, day, key=lambda b: b.day)
            if factor * 4 >= 3 and factor * 3 <= 4 or not 0 < at < len(held):
                continue
            if abs(held[at].close / held[at - 1].close / factor - 1) <= Decimal("0.2"):
                odd.append((line.symbol, day))
    first = f", the first {odd[0][0]} {odd[0][1]}" if odd else ""
    return f"{db} recorded splits not taken: {len(odd)}{first}"


def unheld(db: str, path: Path, lines: list[Line]) -> str:
    """One table row: recorded moves whose held close that day is not the recorded one; goal
    none. A move whose day holds no bar could not be compared, and the row says how many."""
    odd, unseen = [], 0
    for line in lines:
        closes = {b.day: b.close for b in backfill._held(path, line)}
        for day, close in sorted(line.real_moves):
            if day not in closes:
                unseen += 1
            elif closes[day] != close:
                odd.append((line.symbol, day))
    first = f", the first {odd[0][0]} {odd[0][1]}" if odd else ""
    blind = f", not known for {unseen} with no bar" if unseen else ""
    return f"{db} recorded moves not held: {len(odd)}{first}{blind}"


def _last_closes(path: Path, line: Line, now: datetime) -> dict[date, Decimal]:
    """Each day's last five-minute close held for the line."""
    try:
        fives = bars.five(path, line, datetime(1970, 1, 1, tzinfo=UTC), now)
    except (LookupError, FileNotFoundError):  # a line never written holds nothing
        return {}
    return {five.start.date(): five.close for five in fives}  # oldest first: the last one stays


def far(paths: dict[str, Path], lines: list[Line], now: datetime) -> str:
    """One table row: lines with a day whose last five-minute close in the short database and
    daily close in the long one are more than FAR_OFF apart, either way round; goal none. Where no
    day is held by both, nothing was compared and the row says so."""
    row = "short database far from long"
    short, long = paths.get(bars.LIVE), paths.get(bars.HISTORY)
    odd, compared = [], False
    for line in lines:
        if not (short and long):
            break
        last = _last_closes(short, line, now)
        for bar in sorted(backfill._held(long, line), key=lambda b: b.day):
            if bar.day in last:
                compared = True
                if max(last[bar.day], bar.close) > FAR_OFF * min(last[bar.day], bar.close):
                    odd.append((line.symbol, bar.day))
                    break
    if not compared:
        return f"{row}: not known, no day held by both"
    first = f", the first {odd[0][0]} {odd[0][1]}" if odd else ""
    return f"{row}: {len(odd)}{first}"
