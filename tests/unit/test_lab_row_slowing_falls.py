"""g2164's page in our form: SPY bought after three smaller falls in a falling market, five days."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_slowing_falls import SLOWING_FALLS_BLOCKS

FALLS = [96, 94.08, 93.14]  #: down 4, 2 and 1 per cent from 100


def _held(closes: list[float]) -> list[int]:
    """The days, the first being 1, after whose close the row holds its one fund whole."""
    bars = []
    for n, close in enumerate(closes):
        price = Decimal(str(close))
        bars.append(Bar(date(2019, 1, 1) + timedelta(n), price, price, price, price, 1000))
    wants = card_rows.one("g2164").asked([bars], tuple(bar.day for bar in bars))[:, 0].tolist()
    assert set(wants) <= {0.0, 1.0}
    return [n for n, share in enumerate(wants, 1) if share]


def test_spy_is_bought_after_three_smaller_falls_under_its_long_average_for_five_days() -> None:
    """The page's cases, ties, too few days, and signals while held and on the day of the sale."""
    assert "g2164" in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the page"
    assert SLOWING_FALLS_BLOCKS.items() <= blocks.BLOCKS.items(), "its part never joined the list"
    row = card_rows.one("g2164")
    assert (row.lines, row.reads, row.fill) == (("SPY",), ("SPY",), "same_close")
    flat: list[float] = [100] * 200
    again = [94, 91, 89.5, 89, 88.9, 90]  #: three smaller falls end on day 207, four on day 208
    assert _held([*flat, *FALLS, *again]) == [203, 204, 205, 206, 207]
    assert _held([*flat, 99, 97.02, 93.14]) == []  #: each fall larger
    assert _held([*flat, 90, 81, 80]) == []  #: the first two alike, ten per cent each
    assert _held([*flat, 80, 72, 64.8]) == []  #: the last two alike
    assert _held([*flat, 90, 94.5, 92.61, 91.68]) == []  #: two falls alone
    assert _held([*[80] * 200, 100, *FALLS]) == []  #: far over the average
    assert _held([*flat[:197], *FALLS]) == [200]
    assert _held([*flat[:196], *FALLS]) == []  #: 199 closes known
    level = [*[98.4] * 195, 100, 99, 98.5, 98.4]
    assert _held([96.1, *level]) == []  #: exactly on the average
    assert _held([96.2, *level]) == [200]
