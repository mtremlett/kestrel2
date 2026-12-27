"""The house's 25-day Aroon cross as a row (page g426), asked its page's cases."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows


def _aroon_bars(closes: list[int]) -> list[Bar]:
    """The page's bars: each open the close before, high and low the outer two of open and close."""
    out = []
    for n, c in enumerate(closes):
        o, close = Decimal(closes[max(n - 1, 0)]), Decimal(c)
        high, low = max(o, close), min(o, close)
        out.append(Bar(date(2020, 1, 1) + timedelta(n), o, high, low, close, 10**6))
    return out


def _aroon_held(closes: list[int]) -> list[int]:
    row = card_rows.one("g426")
    assert (row.lines, row.fill) == (("SPY",), "next_open")
    bars = _aroon_bars(closes)
    return [int(w > 0) for w in row.asked([bars], tuple(b.day for b in bars))[:, 0]]


def test_the_aroon_row_buys_on_day_39_and_sells_on_day_80_as_its_page_says() -> None:
    assert (card_rows.CARDS / "g426.toml").exists(), "the page has no row"
    closes = [100 - n for n in range(30)] + [73 + 2 * n for n in range(39)]
    closes += [146 - 3 * n for n in range(20)]
    assert _aroon_held(closes) == [0] * 38 + [1] * 41 + [0] * 10
    assert _aroon_held([100 + n for n in range(60)]) == [0] * 60
