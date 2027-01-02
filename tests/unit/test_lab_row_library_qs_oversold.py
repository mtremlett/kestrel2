"""The oversold S&P 500 on SPY: in with the 3 day RSI under 20, out over yesterday's high."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows

NAME = "QS-what-happens-when-stock-markets-are-oversold"


def _held(closes: list[float]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in."""
    bars = [
        Bar(date(2018, 1, 1) + timedelta(n), c, c + Decimal("0.5"), c, c, 1000)
        for n, c in enumerate(Decimal(str(close)) for close in closes)
    ]
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_spy_is_bought_with_its_three_day_rsi_under_20_and_sold_over_yesterdays_high() -> None:
    """After a rise of 1, a fall of x leaves gains of 2 against losses of 3x. Highs are 0.5 up."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("SPY",), "same_close", "as_traded")
    flat = [100.0] * 30
    assert _held([*flat, 101, 98.4, 99]) == [], "2 of 9.8 is 20.4, and 2 days would buy"
    assert _held([*flat, 101, 98.3, 99]) == [32], "2 of 10.1 is 19.8, and 4 days would not buy"
    assert _held([*flat, 99, 99.5, 99.5, 100.1]) == [31, 32, 33], "at the high holds, over sells"
    assert _held([*flat, 99, 98, 97, 97.4]) == [31, 32, 33, 34], "a small rise is under the high"
