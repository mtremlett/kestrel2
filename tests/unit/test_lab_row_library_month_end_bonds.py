"""The ten-year note's month end on IEF: in 4, 5 or 6 trading days before the last, out on it."""

from datetime import date

import numpy as np

from desk import venues
from lab import card_rows

Trades = list[tuple[date, float]]


def _trades(name: str, first: date, last: date) -> Trades:
    """Each purchase and sale in turn, its day and its close: 100 on the first day, then 1 more."""
    row = card_rows.one(name)
    assert (row.lines, row.fill) == (("IEF",), "same_close")
    days = venues.sessions("US", first, last)
    closes = 100.0 + np.arange(len(days))
    on = row.decide(closes[:, None], days)[:, 0] > 0
    return [(day, closes[n]) for n, day in enumerate(days) if on[n] != (n > 0 and on[n - 1])]


def test_ief_is_bought_four_to_six_days_before_the_months_last_and_sold_on_it() -> None:
    """August 2026, and November with Thanksgiving inside the days counted."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    bought = {
        4: [(date(2026, 8, 25), 106), (date(2026, 11, 23), 105)],
        5: [(date(2026, 8, 24), 105), (date(2026, 11, 20), 104)],
        6: [(date(2026, 8, 21), 104), (date(2026, 11, 19), 103)],
    }
    wanted = {f"kaufman_month_end_bonds_{n}" for n in bought}
    assert wanted <= names, f"settings with no row: {sorted(wanted - names)}"
    for n, (august, november) in bought.items():
        name = f"kaufman_month_end_bonds_{n}"
        summer = _trades(name, date(2026, 8, 17), date(2026, 9, 10))
        assert summer == [august, (date(2026, 8, 31), 110)], name
        autumn = _trades(name, date(2026, 11, 16), date(2026, 12, 9))
        assert autumn == [november, (date(2026, 11, 30), 109)], name
