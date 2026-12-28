"""g2164's page: three falls in a row, each smaller, under the 200-day average."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_slowing_falls import SLOWING_FALLS_BLOCKS


def _held(name: str, closes: list[float]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    bars = []
    for n, close in enumerate(closes):
        c = Decimal(str(close))
        bars.append(Bar(date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5), c, c, c, c, 1000))
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_three_falls_each_smaller_under_the_long_average_are_bought_for_five_days() -> None:
    """The page's worked cases, and each part of the rule missed by one step."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert "g2164" in names, "page with no row: g2164"
    assert SLOWING_FALLS_BLOCKS.items() <= blocks.BLOCKS.items(), "its part never joined the list"
    row = card_rows.one("g2164")
    assert (row.lines, row.fill) == (("SPY",), "same_close")
    level, falls = [100.0] * 200, [96.0, 94.08, 93.14]
    after = [93.5, 93.0, 92.8, 92.7, 95.0, 96.0]  #: three smaller falls again on day 207
    assert _held("g2164", [*level, *falls, *after]) == [203, 204, 205, 206, 207]
    on_sale = [93.0, 95.0, 93.0, 92.0, 91.5]  #: and on day 208, the day of the sale
    assert _held("g2164", [*level, *falls, *on_sale]) == [203, 204, 205, 206, 207]
    assert _held("g2164", [*level, 99.0, 97.02, 93.14]) == []  #: each larger
    assert _held("g2164", [*level, 98.0, 96.04, 95.0]) == []  #: the first two alike
    assert _held("g2164", [*level, 96.0, 94.08, 92.1984]) == []  #: the last two alike
    assert _held("g2164", [*level, 90.0, 94.5, 92.61, 91.68]) == []  #: two falls alone
    assert _held("g2164", [*[80.0] * 200, 100.0, *falls]) == []  #: over the average
    edge = [94.0] * 196  #: with 100 and the falls, 200 closes in all
    assert _held("g2164", [*edge[1:], 100.0, *falls]) == []  #: 199 are too few
    assert _held("g2164", [*edge, 100.0, *falls]) == [200]
    drop = [200.0, *[93.0] * 195, 94.5, 94.0, 93.6, 93.35]  #: the 200th close back alone holds it
    assert _held("g2164", drop) == [200]
    assert _held("g2164", [93.0, *drop[1:]]) == []
