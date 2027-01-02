"""Which session of a line's venue a bar is due to be of."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from desk import venues
from desk.lines import Line

#: how long after a close its session's bars may still be on their way: 'Price data is not good'
#: went to his phone 4 minutes after New York shut (28 Dec), for bars not yet collected
CLOSE_GRACE = timedelta(minutes=30)


def last_session(line: Line, now: datetime) -> date:
    """The last session of the line's venue that had ended by now."""
    for back in range(10):
        day = now.date() - timedelta(back)
        if venues.sessions(line.venue, day, day) and venues.hours(line.venue, day).auction <= now:
            return day
    raise LookupError(f"{line.venue}: no session ended in the ten days to {now}")


def due(line: Line, name: str, now: datetime) -> date:
    """The session a span's newest bar is due to be of: the venue's last one ended CLOSE_GRACE
    ago (a week's: of that week or the one before)."""
    day = last_session(line, now - CLOSE_GRACE)
    return day - timedelta(day.weekday() + 7) if name == "1wk" else day
