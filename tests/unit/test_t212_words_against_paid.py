"""A Trading 212 stop is told with its loss or gain on what he paid (RB-1231)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from desk.store import Bar
from desk.t212_dip import Gap
from desk.t212_one import One, Seen, decide
from desk.t212_track import Holding, Plan
from desk.t212_words import message, row

D = Decimal
TODAY = date(2026, 12, 31)
AT = datetime(2026, 12, 31, 9, 0, tzinfo=UTC)
FRESH = ("", "Price 3 min old.")
PAID = D("12.59")


def _look(price: str, high: str | None, agreed: str = "11.00") -> One:
    """A first look at a hundred shares bought at 1,259p, after a gap up when a high is given."""
    held = Holding("X", "3ANT", D(100), PAID, date(2026, 12, 30), "GBX")
    bar = Bar(TODAY, PAID, PAID, PAID, PAID, 1)
    plan = Plan(held, bar, D(1), (D(20), D(22), D(24)), 0, D(agreed))
    gap = Gap(TODAY, PAID, D("13.67"), D(high)) if high else None
    return decide(Seen(AT, TODAY, held, D(price), (), plan, dip=D("0.16814"), gap=gap), None)


def test_a_stop_is_told_with_what_it_loses_or_makes_on_what_he_paid() -> None:
    under = _look("13.67", "13.67")
    over = _look("14.50", "15.50")
    level = _look("13.67", None, agreed="12.59")
    for told in (message, row):
        said = told(under, FRESH)
        assert "1,137.15p" in said and "£229.85" in said, said  #: the stop has not moved
        assert "£121.85 less than you paid" in said, said
        said = told(over, FRESH)
        assert "1,289.38p" in said and "£30.38 more than you paid" in said, said
        said = told(level, FRESH)
        assert "1,259.00p" in said and "what you paid" in said, said
        assert "than you paid" not in said, said
        #: a price under its stop brings the price, not the stop
        assert "£259.00 less than you paid" in told(_look("10.00", None), FRESH)
        assert "you paid" not in told(under, ("STALE: ", "STALE: last trade not known.")), said
