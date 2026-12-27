"""card_anchors - THE DATED DAYS A FAITHFUL CARD'S WINDOW MAY SIT AT.

Each is known beforehand: New York's calendar as planned, a rule of the month, or a list under
`lab/card_lists` with its source beside it. A list begins and ends, and no day
is answered for before it (`first_known`), near its end or after it (`last_known`)."""

from __future__ import annotations

import tomllib
from bisect import bisect_left, bisect_right
from collections.abc import Callable, Iterator, Mapping
from datetime import date, timedelta
from functools import cache
from pathlib import Path

import numpy as np

from desk import venues

DATE_LISTS = Path(__file__).with_name("card_lists")  #: a file a list: its source, its dates by year
A_WEEK = timedelta(7)  #: what each side of a full moon is its own (g3473b); what a list's end needs
CLASH = -6  #: g3053: weekdays before a meeting from which they are counted to it, not from the last
EVEN, LAST_EVEN = {9, 0, 1, 2, 3}, 33  #: g3053: -1 to 3, 9 to 13, 19 to 23 and 29 to 33


@cache
def planned(year: int) -> tuple[date, ...]:
    """A year's New York sessions as the exchange's own rules set them beforehand."""
    shut, first = venues.RULES["US"](year), date(year, 1, 1)
    days = (first + timedelta(n) for n in range((date(year + 1, 1, 1) - first).days))
    return tuple(day for day in days if day.weekday() < 5 and day not in shut)


@cache
def listed(name: str) -> tuple[date, ...]:
    """A list's dates, refused unless each is after the one before and no year is left out."""
    text = (DATE_LISTS / f"{name}.toml").read_text("utf-8")  # bounded: one list
    years = tomllib.loads(text)["days"]
    days = [date.fromisoformat(f"{year}-{day}") for year in years for day in years[year]]
    if (
        days != sorted(set(days))
        or not all(years.values())
        or len(years) != days[-1].year - days[0].year + 1
    ):
        raise ValueError(f"{name}: a date out of its order, or a year left out")
    return tuple(days)


def _between(name: str, year: int) -> Iterator[tuple[date, date, date]]:
    """Each session of a year between two of a list's dates, the one on or before it first."""
    dates = listed(name)
    for day in planned(year):
        if 0 < (at := bisect_right(dates, day)) < len(dates):
            yield day, dates[at - 1], dates[at]


def _even_fed_days(year: int) -> list[date]:
    """g3053: the sessions of the even weeks counted, Mondays to Fridays with the holidays in, from
    the last scheduled meeting's last day, or to the next one's when it is six off or less."""
    days = list[date]()
    for day, last, following in _between("fed_meetings", year):
        to_next, since = np.busday_count([following, last], day)
        if to_next == -1 or (to_next < CLASH and since <= LAST_EVEN and since % 10 in EVEN):
            days.append(day)
    return days


def _new_moon_days(year: int) -> list[date]:
    """g3473b: the sessions over seven days from every full moon."""
    apart = _between("full_moons", year)
    return [day for day, was, to in apart if was + A_WEEK < day < to - A_WEEK]


#: each by name: the list it comes from, if any, and one year's days
DATED: Mapping[str, tuple[str, Callable[[int], list[date]]]] = {
    #: the session before the 16th is the 15th's, or the last there was (g2706)
    "after_the_15th": ("", lambda year: [date(year, month, 16) for month in range(1, 13)]),
    "even_fed_days": ("fed_meetings", _even_fed_days),
    "gold_holidays": (
        "gold_holidays",
        lambda year: [day for day in listed("gold_holidays") if day.year == year],
    ),
    "new_moon_days": ("full_moons", _new_moon_days),
}


def last_known(anchor: str, bought: int = 0) -> date:
    """The last day an anchor can be asked for: a week before its list's last date, and, for a
    window bought so many sessions before an anchor (`bought` below 0), the day before the close
    it would be bought at for a date added a week after the list's end; or no end."""
    named, _ = DATED.get(anchor, ("", None))
    if not named:
        return date.max
    return answers_until(anchor, listed(named)[-1], bought)


def answers_until(anchor: str, end: date, bought: int) -> date:
    """`last_known` of a list that ends at `end`."""
    if bought >= 0:
        return end - A_WEEK
    sessions = [day for year in (end.year - 1, end.year, end.year + 1) for day in planned(year)]
    at = bisect_left(sessions, end + A_WEEK) + bought
    if not 0 <= at < len(sessions):
        raise ValueError(f"{anchor}: {-bought} sessions before {end + A_WEEK} are not counted")
    soonest = sessions[at]
    return min(end - A_WEEK, soonest - timedelta(1))


def first_known(anchor: str) -> date:
    """The first day an anchor can be asked for: its list's first date, for the days counted between
    two; gold's holidays, each its own, from the start of their first year; or no beginning."""
    named, _ = DATED.get(anchor, ("", None))
    first = listed(named)[0] if named else date.min
    return first.replace(month=1, day=1) if anchor == "gold_holidays" else first
