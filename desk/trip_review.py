"""A closed paper trade's review line: the worst and best price it stood at while held (RB-795)."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from desk.book_fills import RoundTrip
from desk.store_parts import Bar


@dataclass(frozen=True)
class TripReview:
    """How far a closed trade stood against and for the desk while held."""

    worst: Decimal  #: the lowest price the line touched from the buy day to the sell day
    best: Decimal  #: the highest price the line touched in those days


def review(trip: RoundTrip, bars: Sequence[Bar]) -> TripReview | None:
    """The trade's worst and best price over its held days, both ends counted, read from the
    line's daily bars alone; None when no bar falls in those days (not known, never a number)."""
    held = [b for b in bars if trip.buy.day <= b.day <= trip.sell.day]
    if not held:
        return None
    return TripReview(min(b.low for b in held), max(b.high for b in held))
