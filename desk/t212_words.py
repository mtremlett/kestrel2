"""t212_words - HOW OLD THE PRICE IS IN WHAT HE IS TOLD OF A HOLDING ON TRADING 212 (his 22 Dec):
a message on a late price says so first, so a stop signal never looks fresher than it is. No
broker, no clock and no file is asked here."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta

from desk import venues
from desk.lines import Line
from desk.spans import Timed
from desk.t212_track import shown

PRICE_LATE = timedelta(minutes=5)  #: a price older than this is said LATE (his 22 Dec)


def dated(line: Line | None, seen: Sequence[Timed], unit: str, at: datetime) -> tuple[str, str]:
    """HOW OLD A PRICE IS: the word that heads a message (none when fresh) and the line that ends
    it. Trading 212 gives its price no time, so the age is that of the newest dated price the desk
    holds, from the start of its minute: LATE when over PRICE_LATE, NOT KNOWN with none. A minute
    with no trade carries the last trade's price, so that trade's time is told too."""
    read = f"Price read {venues.uk_time(at):%H:%M} UK (Trading 212 gives it no time)"
    shut = " The market is shut." if line and venues.open_at(line.venue, at) is None else ""
    if not seen:
        return "PRICE AGE NOT KNOWN, ", f"{read}; the desk holds no dated price for it.{shut}"
    newest, trade = seen[-1], next((b for b in reversed(seen) if b.volume), None)
    minutes = -((newest.start - at) // timedelta(minutes=1))
    age = f"{minutes} min" if minutes < 120 else f"{minutes // 60} h {minutes % 60} min"
    late = at - newest.start > PRICE_LATE
    dealt = "" if trade is None or trade is newest else f", last traded {_clock(trade.start)}"
    told = (
        f"{read}; newest dated price {shown(newest.close, unit)} at {_clock(newest.start)}"
        f" UK{dealt}, {age} old{': LATE' if late else ''}.{shut}"
    )
    return (f"LATE by {age}, " if late else ""), told


def _clock(moment: datetime) -> str:
    return f"{venues.uk_time(moment):%a %d %b %H:%M}"
