"""RB-1148 asked two ways to move a stop; his stayed, and is asked here of the same made-up days."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from desk import lines, t212_track, venues
from desk.store import Bar

Shape = tuple[str, str, str, str]  #: a day's open, high, low and close
FLAT: Shape = ("100", "101", "99", "100")  #: its low is the agreed stop, so one R is 1
TOUCH: Shape = ("100.2", "101.5", "100.1", "101.2")  #: reaches one R and not two
DIP: Shape = ("101", "101.1", "99.5", "101")  #: under what was paid, over the first stop


def _bars(after: list[Shape]) -> list[Bar]:
    """Sixty flat days, then the days given."""
    shapes = [FLAT] * 60 + after
    days = list(venues.sessions("LSE", date(2025, 1, 2), date(2025, 12, 31)))[: len(shapes)]
    return [
        Bar(day, Decimal(o), Decimal(h), Decimal(low), Decimal(c), 1000)
        for day, (o, h, low, c) in zip(days, shapes, strict=True)
    ]


def test_each_way_of_moving_a_stop_wins_where_it_should() -> None:
    """Bought at the last flat close: once one R is reached the agreed stop is what was paid and
    a stop that only trails is lower, so a small dip sells the first and not the second."""
    line, seen = lines.held("LSE", "VUAG"), _bars([TOUCH])
    paid = Decimal(100)
    held = t212_track.Holding(str(line.isin), "VUAG", Decimal(3), paid, seen[59].day, "GBP")
    made = t212_track.plan(line, held, seen)
    assert made.reached == 1 and made.lift(1) == paid
    assert made.swing < Decimal(DIP[2]) < made.lift(1), "the dip is between the two stops"
