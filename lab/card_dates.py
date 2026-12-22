"""card_dates - THE CALENDAR WINDOWS A FAITHFUL CARD MAY NAME.

A window sits at an anchor, a point between two sessions of the exchange's own calendar: session
-1 is the last one before it, 1 the first on it or after, and there is no 0. It is bought at the
close of session `from` and sold at the close of session `to`. The dates are the calendar's and
never the data's, so no later day changes an answer; it holds the few closings nobody could
foresee (a storm, a day of mourning) as it holds the rest."""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
from numpy.typing import NDArray

from desk import venues

EASTER_MONTHS = (3, 4)  #: Good Friday is the exchange's only holiday in them, and no card's here


def _month_ends(year: int) -> list[date]:
    """The first day of each month: what each month's last session comes before."""
    return [date(year, month, 1) for month in range(1, 13)]


def _us_holidays(year: int) -> list[date]:
    """The days New York shuts for a named holiday, Good Friday apart; one that falls on a Saturday
    and shuts nothing is left out."""
    named = [day for day in venues.RULES["US"](year) if day.month not in EASTER_MONTHS]
    return [day for day in named if not venues.sessions("US", day, day)]


#: each kind of anchor by name, asked for one year's days; any other is a day of the year, "12-25"
ANCHORS: Mapping[str, Callable[[int], list[date]]] = {
    "month_end": _month_ends,
    "us_holidays": _us_holidays,
}


def _session(name: str, value: Any) -> int:
    """How far on from the first session on or after the anchor a count of sessions is."""
    if type(value) is not int or not value:
        raise ValueError(f"window {name}: {value!r} is no count of sessions, nor is 0")
    return value - (value > 0)


@dataclass(frozen=True)
class Window:
    """Held from one session's close to another's, both counted from every anchor. Made only by
    `Window.parse`."""

    anchor: str
    first: int  #: where it is bought, counted on from the first session on or after the anchor
    last: int  #: where it is sold, counted alike

    @classmethod
    def parse(cls, raw: Mapping[str, Any]) -> Window:
        """The window a row describes, or a ValueError naming what is wrong with it."""
        if set(raw) != {"anchor", "from", "to"}:
            raise ValueError(f"window: takes anchor, from and to, got {sorted(raw)}")
        first, last = _session("from", raw["from"]), _session("to", raw["to"])
        if first >= last:
            raise ValueError(f"window: from {raw['from']} is not before to {raw['to']}")
        window = cls(str(raw["anchor"]), first, last)
        try:
            window._anchors(2023)  # no leap year: a day that every year has
        except ValueError:
            known = sorted(ANCHORS)
            raise ValueError(f"window anchor {window.anchor!r}: no MM-DD nor of {known}") from None
        return window

    def _anchors(self, year: int) -> list[date]:
        """The anchor's days in one year."""
        if self.anchor in ANCHORS:
            return ANCHORS[self.anchor](year)
        month, day = self.anchor.split("-")
        return [date(year, int(month), int(day))]

    def held(self, days: tuple[date, ...]) -> NDArray[np.bool_]:
        """Whether it is held after each day's close. Windows that touch or overlap are held as
        one; one whose buying close came before the first day is not joined late; a buying or
        selling day missing from inside the days is refused."""
        #: from the year before, so a window counted from an anchor long past is seen as begun
        years = range(max(days[0].year - 1, venues.CALENDAR_YEARS["US"].start), days[-1].year + 2)
        sessions = venues.sessions("US", date(years[0], 1, 1), date(years[-1], 12, 31))
        opens = bisect_left(sessions, days[0])
        inside, trades = set[date](), set[date]()
        for anchor in (a for year in years for a in self._anchors(year)):
            after = bisect_left(sessions, anchor)
            bought, sold = after + self.first, after + self.last
            if bought >= opens:
                inside.update(sessions[bought:sold])
                trades.update((*sessions[bought : bought + 1], *sessions[sold : sold + 1]))
        if lost := sorted(d for d in trades - set(days) if d < days[-1]):
            raise ValueError(f"window {self.anchor}: its session {lost[0]} is not among the days")
        return np.array([day in inside for day in days], dtype=np.bool_)
