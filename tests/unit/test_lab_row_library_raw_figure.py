"""SPY bought as the smoothed Daily Raw Figure falls under 0.30, sold as it climbs over 0.70."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own_raw_figure import RAW_FIGURE_BLOCKS

NAME = "kaufman_drf_oscillator"
#: a day's open and close in a range of 95 to 105: raw figures of 0, 0.3, 0.5 and 1
LOW, THREE_TENTHS, HALF, HIGH = (105, 95), (102, 98), (100, 100), (95, 105)
STILL = (0, 0)  #: a day of one price, which has no figure


def _bar(n: int, day: tuple[int, int]) -> Bar:
    """The bar of day `n`."""
    when, price = date(2018, 1, 1) + timedelta(n), Decimal(100)
    if day == STILL:
        return Bar(when, price, price, price, price, 1000)
    return Bar(when, Decimal(day[0]), Decimal(105), Decimal(95), Decimal(day[1]), 1000)


def _held(days: list[tuple[int, int]]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in."""
    bars = [_bar(n, day) for n, day in enumerate(days)]
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_spy_is_bought_as_the_raw_figure_falls_under_thirty_and_sold_over_seventy() -> None:
    """From 1, days of 0 make 0.7, 0.49, 0.343 and 0.2401; then days of 1 make 0.46807, 0.627649
    and 0.7393543."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    assert list(RAW_FIGURE_BLOCKS) == ["raw_figure_crosses_under", "raw_figure_crosses_over"]
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("SPY",), "next_open", "as_traded")
    down, up = [LOW], [HIGH]
    held = _held([*up, *down * 4, *up * 4])
    assert held == [5, 6, 7], "bought under 0.30 on day 5, sold over 0.70 on day 8"
    assert _held([HALF, *down * 2]) == [3], "0.35 is not under, 0.245 is"
    assert _held([THREE_TENTHS] * 9) == [], "exactly 0.30 is not under"
    assert _held([THREE_TENTHS, LOW]) == [2], "and 0.21 after it is"
    assert _held(down * 9) == [], "under on the first day is no crossing"
    assert _held([*up, *down * 3, STILL, *down]) == [6], "a day of one price is passed over"
