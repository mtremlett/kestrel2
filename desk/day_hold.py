"""day_hold - A FIVE-TIMES LINE IS SOLD ON ITS TENTH TRADING DAY, whatever its rule still says."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date

from desk import venues
from desk.lines import Line
from desk.strategy import Action, Decision

FIVE, DAYS = 5, 10  #: the leverage held no longer than DAYS trading days of its own venue


def overheld(
    held: Mapping[str, tuple[str, date]], lines: Mapping[str, Line], day: date
) -> tuple[Decision, ...]:
    """One sale, in the name of its holding rule, for each held line of five times bought DAYS or
    more sessions of its venue before day: the session count leaves out the day it was bought."""
    return tuple(
        Decision(rule, symbol, day, Action.SELL)
        for symbol, (rule, bought) in held.items()
        if lines[symbol].leverage == FIVE
        and len(venues.sessions(lines[symbol].venue, bought, day)) - 1 >= DAYS
    )


def with_overheld(
    decided: tuple[Decision, ...],
    holders: Mapping[str, tuple[str, date]],
    due: Mapping[str, Line],
    day: date,
) -> tuple[Decision, ...]:
    """The day's decisions and a sale for each overheld due line no rule is already selling."""
    sold = {d.symbol for d in decided if d.action is Action.SELL}
    old = {s: h for s, h in holders.items() if s in due and s not in sold}
    return (*decided, *overheld(old, due, day))
