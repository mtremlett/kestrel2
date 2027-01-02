"""history_pace - WHEN EACH DEEP PAGE IS ASKED OF THE BROKER: at its true moment, and while a
watched line's market is open no more than the pull's share of the broker's ten minutes, so the
crash watch keeps the rest (RB-700)."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from datetime import date, datetime, timedelta

from desk import history, venues
from desk.history import Got
from desk.lines import POLLED_LINES, Line

DEEP_SHARE = 30  #: deep pages in any DEEP_WINDOW while a watched market is open
DEEP_WINDOW = 600.0  #: seconds of the broker's ten-minute window


class Late(Exception):
    """The next deep page's turn comes only after the job's deadline."""


def asker(
    now: datetime, wait: history.Wait, clock: history.Clock, ends: float | None = None
) -> Callable[[Line, str, date], Got]:
    """What asks one deep page at its true moment, now plus the time gone since: a round refuses
    it. A page past DEEP_SHARE waits its turn while a market is open, or is Late where that turn
    is past the deadline `ends`."""
    began, asked = clock(), deque[float](maxlen=DEEP_SHARE)
    watched = {x.venue for x in POLLED_LINES}

    def ask(line: Line, frame: str, end: date) -> Got:
        moment = now + timedelta(seconds=clock() - began)
        hold = asked[0] + DEEP_WINDOW - clock() if len(asked) == DEEP_SHARE else 0.0
        if hold > 0 and any(venues.open_at(v, moment) for v in watched):
            if ends is not None and clock() + hold >= ends:
                raise Late
            wait(hold)
        asked.append(clock())
        at = now + timedelta(seconds=clock() - began)
        return history.page(line, frame, end, at, wait)

    return ask
