"""store_depth - HOW FAR BACK EACH SHORT TIMEFRAME IS OWED: its source's depth to a first bar."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from desk.spans import FIVE

#: calendar days back from today the free source holds each short timeframe
HELD_BACK = {"1m": 30, "2m": 60, FIVE: 60, "10m": 60, "15m": 60, "30m": 60}

#: the broker's paced history owes these back to the full-grid design's depth (RB-700)
BROKER_DEEP, BROKER_FROM = (FIVE, "15m", "30m"), date(2020, 10, 1)

FROM_1M = ("2m", "10m")  #: rolled from 1m, owed to its first day


def owed_back(first: Mapping[str, date], today: date) -> dict[str, tuple[date, date]]:
    """For each timeframe of a line, by the day of its first held bar: the source's furthest day
    and that first day, where days are owed between them; one already that deep is left out."""
    furthest = {span: reach(span, today) for span in first}
    furthest |= {s: min(furthest[s], first["1m"]) for s in FROM_1M if s in first and "1m" in first}
    return {span: (furthest[span], held) for span, held in first.items() if held > furthest[span]}


def reach(span: str, today: date) -> date:
    """The furthest day a timeframe is owed back to: the broker's depth, else the free source's."""
    return BROKER_FROM if span in BROKER_DEEP else today - timedelta(HELD_BACK[span])


@dataclass(frozen=True)
class Asked:
    """What the sources said of their first days, on the day asked, and what it means."""

    on: date
    first: dict[tuple[str, str], dict[str, date]]
    unanswered: list[tuple[str, str, str]]  #: (source, series, span) that gave no first day
    short: list[tuple[str, str]]  #: held back over fewer whole calendar years than asked
    reaches: list[tuple[str, str]]  #: held back over at least the years asked


def asked(
    sources: Mapping[str, Callable[[str, str], date | None]],
    wanted: Sequence[tuple[str, str]],
    today: date,
    years: int,
) -> Asked:
    """Ask each source once for the first day it holds of each (series, span), fetching nothing.
    A series with no answer at all is neither short nor reaching: it is only unanswered."""
    first: dict[tuple[str, str], dict[str, date]] = {w: {} for w in wanted}
    unanswered = []
    for name, ask in sources.items():
        for series, span in wanted:
            day = ask(series, span)
            if day is None:
                unanswered.append((name, series, span))
            else:
                first[(series, span)][name] = day
    short: list[tuple[str, str]] = []
    reaches: list[tuple[str, str]] = []
    for key, days in first.items():
        if days:
            (reaches if _whole_years(min(days.values()), today) >= years else short).append(key)
    return Asked(today, first, unanswered, short, reaches)


def _whole_years(first: date, today: date) -> int:
    """Whole calendar years from the first day to the end of the year before today's."""
    start = first.year if (first.month, first.day) == (1, 1) else first.year + 1
    return today.year - start
