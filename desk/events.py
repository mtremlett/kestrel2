"""The one events calendar (Q8, BIC-06): a line's day named as it was known at a moment.

The venue's scheduled events come from the one calendar (`venues.events`), the line's earnings
from the collector's raw answers fetched by then (`collector.known`), so a rule or a stop asking
on a past day sees only what the desk could have known that day.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from desk import collector, venues
from desk.lines import Line

EARNINGS = "earnings"  #: the name of a line's own results day


def ahead(root: Path, line: Line, day: date, moment: datetime) -> tuple[str, ...]:
    """The named events of a line's day as known at a moment: its venue's (a bank decision, an
    index rebalance), then its earnings if told by then. Empty is a plain day; a venue or year
    with no calendar raises, never an empty answer."""
    told = day in collector.known(root, line.symbol, moment)
    return venues.events(line.venue, day) + (EARNINGS,) * told
