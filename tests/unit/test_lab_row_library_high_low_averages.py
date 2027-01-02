"""Kaufman's averages of the highs and of the lows on SPY: in over the one, out under the other."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own_high_low_averages import HIGH_LOW_AVERAGE_BLOCKS

NAME = "kaufman_high_low_ma_band"
Day = tuple[float, float]  #: high, low; every day opens and closes at 100
FLAT: Day = (101, 99)


def _held(days: list[Day]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in."""
    bars = []
    for n, day in enumerate(days):
        high, low = (Decimal(str(price)) for price in day)
        bars.append(
            Bar(date(2018, 1, 1) + timedelta(n), Decimal(100), high, low, Decimal(100), 1000)
        )
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_spy_is_bought_over_the_average_high_and_sold_under_the_average_low() -> None:
    """Forty days of 101 and 99 stand before; each average leaves today out."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    assert list(HIGH_LOW_AVERAGE_BLOCKS) == ["high_over_average_high", "low_under_average_low"]
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("SPY",), "next_open", "as_traded")
    flat = [FLAT] * 40
    over: Day = (101.01, 99)
    assert _held([*flat, over, FLAT, FLAT, (101, 98.99), FLAT]) == [41, 42, 43]
    assert _held([*flat, FLAT, FLAT]) == [], "a high that only meets the average"
    assert _held([*flat[1:], over]) == [], "only 39 days stand before it"
    tall: Day = (105, 99)
    assert _held([tall, *flat[1:], (101.1, 99)]) == [], "the average is 101.1, and it is met"
    assert _held([tall, *flat[1:], (101.11, 99)]) == [41], "over the average, under the highest"
    assert _held([tall, *flat, over]) == [42], "the 105 is 41 days back, and gone"
    deep: Day = (101, 95)
    sold = [deep, *flat[1:], over, (101, 98.95)]
    assert _held(sold) == [41], "the 95 is 41 days back: the average low is 99 again"
    kept = [FLAT, deep, *flat[2:], over, (101, 98.95)]
    assert _held(kept) == [41, 42], "the 95 is 40 days back: the average low is 98.9"
