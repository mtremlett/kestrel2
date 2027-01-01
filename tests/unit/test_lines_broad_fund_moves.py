"""The big one-day moves of four broad funds that a second series confirmed are on record as
true (RB-1281), on the research list's line and on the desk's own alike."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from desk.lines import held
from lab import universe
from lab.judge_rung_command import confirmed

TRUE_DAYS = {
    "GLD": {date(2008, 9, 17): "85.4600"},
    "IYR": {date(2008, 12, 11): "31.5000"},
    "XLK": {date(2001, 1, 3): "17.1250"},
    "QQQ": {
        date(2000, 4, 17): "89.625",
        date(2000, 5, 30): "85.5625",
        date(2001, 1, 3): "62.4375",
        date(2001, 4, 18): "45.54999923706055",
    },
}


def test_the_big_days_of_the_broad_funds_are_on_record_as_true() -> None:
    for fund, days in TRUE_DAYS.items():
        record = confirmed(fund)
        assert {day: record.get(day) for day in days} == {d: Decimal(c) for d, c in days.items()}
        listed = [x for x in universe.UNIVERSE if (x.venue, x.symbol) == ("US", fund)]
        assert listed and all(line == held("US", fund) for line in listed)
    assert date(2000, 1, 7) not in confirmed("QQQ")  # no second series settles it
