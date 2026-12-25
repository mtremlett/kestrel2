"""A line's half spread measured from its minute bid and ask quotes, at the open, the close and
over the day: the median and the worst tenth, as a per cent of the middle."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta
from decimal import Decimal
from math import ceil
from statistics import median

from desk import venues

Quote = tuple[datetime, Decimal, Decimal]  #: a minute (UTC), its bid, its ask
Measure = tuple[Decimal, Decimal]  #: the median half spread and its worst tenth, per cent
EDGE = timedelta(minutes=30)  #: the first and the last half hour of continuous trading


def _percent(bid: Decimal, ask: Decimal) -> Decimal:
    """The half spread as a per cent of the middle."""
    return (ask - bid) / 2 / ((ask + bid) / 2) * 100


def _measure(values: list[Decimal], line: str, window: str) -> Measure:
    """The median and the nearest-rank ninetieth percentile of a window's half spreads."""
    if not values:
        raise ValueError(f"{line}: no quote in the {window}: its spread cannot be told")
    ranked = sorted(values)
    return median(ranked), ranked[ceil(len(ranked) * 9 / 10) - 1]


def measure(line: str, venue: str, quotes: Iterable[Quote]) -> dict[str, Measure]:
    """The line's half spread at "open", "close" and over the "day" of continuous trading;
    a crossed or non-positive quote is refused by line and minute, an empty window named."""
    windows: dict[str, list[Decimal]] = {"open": [], "close": [], "day": []}
    for minute, bid, ask in quotes:
        if minute.tzinfo is None:
            raise ValueError(f"{line}: quote at {minute} has no time zone")
        if bid <= 0 or ask < bid:
            raise ValueError(
                f"{line}: quote at {minute:%Y-%m-%d %H:%M} is crossed or unpriced: "
                f"bid {bid} ask {ask}"
            )
        session = venues.hours(venue, minute.date())
        if not session.open <= minute < session.close:
            continue
        value = _percent(bid, ask)
        windows["day"].append(value)
        if minute < session.open + EDGE:
            windows["open"].append(value)
        if minute >= session.close - EDGE:
            windows["close"].append(value)
    return {name: _measure(values, line, name) for name, values in windows.items()}
