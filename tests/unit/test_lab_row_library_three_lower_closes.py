"""Kaufman's three-day trade on SPY: in at the third lower close, out at the close two days on."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows

NAME = "kaufman_three_day_trade"


def _held(closes: list[float]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    bars = [
        Bar(date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5), c, c, c, c, 1000)
        for n, c in enumerate(Decimal(str(close)) for close in closes)
    ]
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_spy_is_bought_at_the_third_lower_close_over_its_average_and_sold_two_days_on() -> None:
    """The sheet's known answer: 110, 109, 108, 107 over the 100-day average buy at 107."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("SPY",), "same_close", "with_dividends")
    fall, low = [110.0, 109, 108, 107], [90.0]
    assert _held([*low * 99, *fall, 108, 109, 110]) == [103, 104]
    assert _held([*low * 99, *fall, 106, 105, 104]) == [103, 104]  # one fall, one trade
    assert _held([*low * 99, 110, 109, 108, 108, 107, 106, 107]) == []  # an equal close: count anew
    assert _held([*low * 96, *fall, 108]) == [100, 101]  # the hundredth day
    assert _held([*low * 95, *fall, 108]) == []  # 99 days: no average yet
    assert _held([120.0] * 99 + [*fall, 108]) == []  # under the average
    # a close of 1,000 counts while it is the hundredth day back, and not the day after
    assert _held([1000, *[100.0] * 95, *fall]) == []
    assert _held([1000, *[100.0] * 96, *fall]) == [101]
