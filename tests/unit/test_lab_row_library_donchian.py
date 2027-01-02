"""Donchian's 20 and 40 day breakout on SPY: in over the 40 days' high, out under the 20's low."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows

NAME = "kaufman_donchian_20_40"
Day = tuple[float, float, float, float]  #: open, high, low, close
Trades = list[tuple[int, float]]
FLAT: Day = (100, 101, 99, 100)
OVER: Day = (100, 101.01, 99, 100)


def _trades(days: list[Day]) -> Trades:
    """Each purchase and sale in turn: the day it is made, the first being 1, and its open."""
    bars = []
    for n, day in enumerate(days):
        opened, high, low, close = (Decimal(str(price)) for price in day)
        bars.append(Bar(date(2018, 1, 1) + timedelta(n), opened, high, low, close, 1000))
    row = card_rows.one(NAME)
    wants = row.asked([bars], tuple(bar.day for bar in bars))[:, 0].tolist()
    turns = [n for n, want in enumerate(wants) if want != (wants[n - 1] if n else 0)]
    return [(n + 2, days[n + 1][0]) for n in turns]


def test_spy_is_bought_over_the_forty_days_high_and_sold_under_the_twenty_days_low() -> None:
    """Every trade worked by hand: the day after its signal, and that day's open."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    row = card_rows.one(NAME)
    assert (row.lines, row.fill) == (("SPY",), "next_open")
    rise: Day = (102, 103, 100, 101)
    fall: Day = (103, 104, 98.99, 100)
    last: Day = (97, 98, 96, 97)
    assert _trades([*[FLAT] * 40, OVER, rise, fall, last]) == [(42, 102), (44, 97)]
    assert _trades([*[FLAT] * 39, OVER, FLAT]) == [], "only 39 days stand before it"
    assert _trades([FLAT] * 42) == [], "a high that only meets theirs"
    tall: Day = (100, 105, 99, 100)
    high: Day = (100, 103, 99, 100)
    assert _trades([tall, *[FLAT] * 39, high, FLAT]) == [], "105 is the oldest of the 40"
    assert _trades([tall, *[FLAT] * 40, high, FLAT]) == [(43, 100)], "and now it is past them"
    deep: Day = (100, 101, 98, 100)
    dips: Day = (100, 101, 98.5, 100)
    sold = [*[FLAT] * 21, deep, *[FLAT] * 19, OVER, dips, FLAT]
    assert _trades(sold) == [(43, 100), (44, 100)], "the 98 is 21 days back"
    kept = [*[FLAT] * 22, deep, *[FLAT] * 18, OVER, dips, FLAT]
    assert _trades(kept) == [(43, 100)], "the 98 is 20 days back, so its low is not broken"
