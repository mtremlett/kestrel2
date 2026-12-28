"""The London lines whose price unit no kept broker listing gives, named before a red morning; and
the cells of a short span that no trade could have filled."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from desk import bars, bars_read, listing
from desk.lines import Line
from desk.quality_kinds import GOLDEN, Finding, Kind


def unlisted(root: Path, lines: tuple[Line, ...], day: date) -> list[str]:
    """One sentence a line, "SYMBOL: no listing kept ...", for each line of a currency with
    several units that no listing kept in either home (the data folder's, the trading desk's) on
    or before the day gives. Reads only what is kept; the broker is never asked."""
    known = listing.units(root, day, lines) | listing.units(root / "desk", day, lines)
    return [
        f"{line.symbol}: no listing kept on or before {day}, so its price unit is not known"
        for line in lines
        if line.symbol not in known
    ]


def whole_hours(path: Path, line: Line, due: date) -> date | None:
    """The newest day in the ten to `due` holding both half hours of some whole hour (the store
    never makes an hour of one half); none when no such hour is held: judged as now."""
    until = datetime.combine(due + timedelta(1), time(), UTC)
    try:
        held = bars.timed(path, line, "30m", until - timedelta(10), until)
    except bars_read.NeverHeld:  # no half-hour bars ever held: judged as now
        return None
    starts = {b.start for b in held}
    whole = [
        s
        for s in starts
        if s + timedelta(minutes=30) in starts and not (s - bars.EPOCH) % timedelta(hours=1)
    ]
    return max(whole).date() if whole else None


def untraded(path: Path, line: Line, due: date) -> Finding | None:
    """NO TRADE when the broker's own daily bar of session `due` holds no share (a golden line is
    never judged so, and an archive's bar proves nothing): no source is asked."""
    if line.symbol in GOLDEN:
        return None
    try:
        source = bars.by_day(path, line).get(due)
    except bars_read.NeverHeld:  # no daily bar ever held: nothing said, the cell judged as now
        return None
    if source != bars.Source.IBKR:
        return None
    if all(b.volume for b in bars.daily(path, line, since=due) if b.day == due):
        return None
    return Finding(f"no share traded on {due}, said by the broker's daily bar", Kind.NO_TRADE, due)
