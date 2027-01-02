"""Fosback's holiday rule on SPY: in at the second close before a holiday, out at the last."""

from datetime import date

import numpy as np

from desk import venues
from lab import card_rows

Trades = list[tuple[date, float]]


def _trades(name: str, first: date, last: date) -> Trades:
    """Each purchase and sale in turn, its day and its close: 100 on the first day, then 1 more."""
    row = card_rows.one(name)
    assert (row.lines, row.fill) == (("SPY",), "same_close")
    days = venues.sessions("US", first, last)
    closes = 100.0 + np.arange(len(days))
    on = row.decide(closes[:, None], days)[:, 0] > 0
    return [(day, closes[n]) for n, day in enumerate(days) if on[n] != (n > 0 and on[n - 1])]


def test_spy_is_bought_two_days_before_a_holiday_and_sold_the_day_before_it() -> None:
    """Thanksgiving, a holiday kept on its Friday, two in two weeks, and Good Friday, none."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    name = "kaufman_holiday_fosback"
    assert name in names, "no row of the sheet"
    autumn = _trades(name, date(2026, 11, 16), date(2026, 12, 4))
    assert autumn == [(date(2026, 11, 24), 106), (date(2026, 11, 25), 107)]
    summer = _trades(name, date(2026, 6, 29), date(2026, 7, 10))
    assert summer == [(date(2026, 7, 1), 102), (date(2026, 7, 2), 103)]
    winter = _trades(name, date(2026, 12, 21), date(2027, 1, 8))
    assert winter == [
        (date(2026, 12, 23), 102),
        (date(2026, 12, 24), 103),
        (date(2026, 12, 30), 106),
        (date(2026, 12, 31), 107),
    ]
    assert _trades(name, date(2026, 3, 23), date(2026, 4, 17)) == []
