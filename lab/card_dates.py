"""card_dates - THE CALENDAR WINDOWS A FAITHFUL CARD MAY NAME.

A window sits at an anchor, a point between two sessions of the exchange's own calendar: session
-1 is the last one before it, 1 the first on it or after, and there is no 0. It is bought at the
close of session `from` and sold at the close of session `to`, or of session `to_next` before the
next anchor of its kind. Sessions are counted on the exchange's calendar as planned, never on
the data nor on a closing nobody foresaw (a storm): a trade due on such a day is made at the next
close there was. A window that `counts` sessions "held" waits one more session for each such day
after its anchor, known by then. So no later day changes an answer.
Anchors other than these few are `lab.card_anchors`', or a row's own `dates`, each with the day it
was `known`, and the `source` of them all: the page or a public calendar, with every date it has
from the first one's year on. A date not known before its day, or before the close it would be
bought at, is refused."""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from functools import cache
from itertools import pairwise
from typing import Any

import numpy as np
from numpy.typing import NDArray

from desk import venues
from lab.card_anchors import DATED, answers_until, first_known, last_known, planned

MOST_SESSIONS = 250  #: from an anchor: under a year, so the anchors a year each way are enough
EASTER_MONTHS = (3, 4)  #: Good Friday is the exchange's only holiday in them, and no card's here


@cache
def _sat(year: int) -> frozenset[date]:
    """The sessions New York held in a year, the days it shut without warning left out."""
    return frozenset(venues.sessions("US", date(year, 1, 1), date(year, 12, 31)))


def _counted(sessions: list[date], anchor: date, by: int) -> date:
    """The session so many on from the first on or after the anchor, kept inside those given."""
    return sessions[min(max(0, bisect_left(sessions, anchor) + by), len(sessions) - 1)]


def _month_ends(year: int) -> list[date]:
    """The first day of each month: what each month's last session comes before."""
    return [date(year, month, 1) for month in range(1, 13)]


def _us_holidays(year: int) -> list[date]:
    """The days New York shuts for a named holiday, Good Friday apart; one that falls on a Saturday
    and shuts nothing is left out."""
    named = [day for day in venues.RULES["US"](year) if day.month not in EASTER_MONTHS]
    return [day for day in named if day not in planned(day.year)]


#: each kind of anchor by name, asked for one year's days; any other is a day of the year, "12-25"
ANCHORS: Mapping[str, Callable[[int], list[date]]] = {
    "month_end": _month_ends,
    "us_holidays": _us_holidays,
    **{name: days for name, (_, days) in DATED.items()},
}


def _session(name: str, value: Any) -> int:
    """How far on from the first session on or after the anchor a count of sessions is."""
    if type(value) is not int or not 1 <= abs(value) <= MOST_SESSIONS:
        raise ValueError(f"window {name}: {value!r} is no count of 1 to {MOST_SESSIONS} sessions")
    return value - (value > 0)


def _own(raw: Mapping[str, Any], first: int) -> tuple[date, ...]:
    """A row's own dates, each known before the day and the close it would first be used at."""
    if not str(raw["source"]).strip():
        raise ValueError("window source: says not where the dates are from")
    if not raw["dates"]:
        raise ValueError("window: no dates")
    days = list[date]()
    for each in raw["dates"]:
        if set(each) != {"day", "known"} or {type(v) for v in each.values()} != {date}:
            raise ValueError(f"window dates: {each} is not a day and known, two dates")
        day, known = each["day"], each["known"]
        sessions = [d for year in range(day.year - 1, day.year + 2) for d in planned(year)]
        if known >= min(day, _counted(sessions, day, first)):
            raise ValueError(f"window dates: {day} was not known in time, only on {known}")
        days.append(day)
    if days != sorted(set(days)):
        raise ValueError("window dates: each must be after the one before, out of order")
    return tuple(days)


@dataclass(frozen=True)
class Window:
    """Held from one session's close to another's, both counted from every anchor. Made only by
    `Window.parse`."""

    anchor: str
    first: int  #: where it is bought, counted on from the first session on or after the anchor
    last: int  #: where it is sold, counted alike
    planned: bool = True  #: counted in planned sessions; else, from the anchor on, in those held
    to_next: bool = False  #: `last` is counted back from the next anchor, not on from its own
    dates: tuple[date, ...] = ()  #: a row's own anchors, in place of a named one

    @classmethod
    def parse(cls, raw: Mapping[str, Any]) -> Window:
        """The window a row describes, or a ValueError naming what is wrong with it."""
        end = "to_next" if "to_next" in raw and "dates" not in raw else "to"
        needs = {"dates", "source"} if "dates" in raw else {"anchor"}
        if not needs | {"from", end} <= set(raw) <= needs | {"from", end, "counts"}:
            raise ValueError(
                f"window: takes {sorted(needs)}, from, to and counts, got {sorted(raw)}"
            )
        if (counts := raw.get("counts", "planned")) not in ("planned", "held"):
            raise ValueError(f"window counts: {counts!r} is neither planned nor held")
        first, last = _session("from", raw["from"]), _session(end, raw[end])
        if last >= 0 if end == "to_next" else first >= last:
            raise ValueError(f"window: from {raw['from']} is not before {end} {raw[end]}")
        anchor = str(raw.get("anchor", "its own dates"))
        dates = _own(raw, first) if "dates" in raw else ()
        window = cls(anchor, first, last, counts == "planned", end == "to_next", dates)
        try:
            window._anchors(2023)  # no leap year: a day that every year has
        except ValueError:
            known = sorted(ANCHORS)
            raise ValueError(f"window anchor {window.anchor!r}: no MM-DD nor of {known}") from None
        return window

    @property
    def known(self) -> date:
        """The first day it can answer for."""
        return date(self.dates[0].year, 1, 1) if self.dates else first_known(self.anchor)

    def _anchors(self, year: int) -> list[date]:
        """The anchor's days in one year."""
        if self.dates:
            return [day for day in self.dates if day.year == year]
        if self.anchor in ANCHORS:
            return ANCHORS[self.anchor](year)
        month, day = self.anchor.split("-")
        return [date(year, int(month), int(day))]

    def _runs(self, years: range) -> list[tuple[date, date]]:
        """The close each trade is bought at and the one it is sold at, over some years: windows
        that touch or overlap are one trade."""
        sessions = [day for year in years for day in planned(year)]
        sat = sessions if self.planned else [d for d in sessions if d in _sat(d.year)]
        anchors = sorted(a for year in years for a in self._anchors(year))
        ends = pairwise(anchors) if self.to_next else zip(anchors, anchors, strict=True)
        runs = list[tuple[date, date]]()
        for anchor, end in ends:
            bought = _counted(sat if self.first >= 0 else sessions, anchor, self.first)
            sold = _counted(sat if self.last >= 0 else sessions, end, self.last)
            if runs and bought <= runs[-1][1]:
                bought, sold = runs[-1][0], max(sold, runs.pop()[1])
            runs.append((bought, sold))  #: sold first, in a month too short for it: never held
        return runs

    def held(self, days: tuple[date, ...]) -> NDArray[np.bool_]:
        """Whether it is held after each day's close. A trade whose buying close came before the
        first day is not joined late. Counted in sessions `held`, a day shut without warning is one
        more to wait. A day New York was shut, a trading day missing from inside the days, and a day
        before the first or after the last its anchor is known for are refused by date."""
        if days[0] < self.known:
            raise ValueError(
                f"window {self.anchor}: its dates begin on {self.known}, not {days[0]}"
            )
        if days[-1] > (
            known := answers_until(self.anchor, self.dates[-1], self.first)
            if self.dates
            else last_known(self.anchor, self.first)
        ):
            raise ValueError(f"window {self.anchor}: its dates end on {known}, before {days[-1]}")
        inside, trades = set[date](), set[date]()
        for bought, sold in self._runs(range(days[0].year - 1, days[-1].year + 2)):
            if bought >= days[0]:
                inside.update(day for day in days if bought <= day < sold)
                trades.update((bought, sold))
        opened = set(venues.sessions("US", days[0], days[-1]))
        if wrong := sorted((set(days) - opened) | (trades & opened - set(days))):
            raise ValueError(f"window {self.anchor}: {wrong[0]} is no session, or one not given")
        return np.array([day in inside for day in days], dtype=np.bool_)
