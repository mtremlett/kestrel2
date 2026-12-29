"""g2127's page, our long half: SPY bought on a dip in a rising long trend, sold on the bounce."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_long_trend_dip import LONG_TREND_DIP_BLOCKS

#: the page's three runs, each a rise or a fall of half a point a day and then its own days
RISE = [100 + n / 2 for n in range(130)]
FIRST = [
    *[162.5, 160.5, 158.5, 159, 161, 166, 165, 161.5, 160, 162.8, 158, 150, 140, 128, 120, 125],
    *[131, 129, 122, 118, 117.9, 118.5, 116, 112, 110, 111, 114, 113.8, 113.2, 109, 108],
]
SECOND = [145, 125, 129, 131, *[139] * 10, 138.5, 140, 125]
FALL = [200 - n / 2 for n in range(126)]
THIRD = [130, 130, 150, 141, 140.5, 141, 139, 175, 176, 170, 168, 177, *[180] * 8, 172, 171]


def _held(closes: list[float]) -> list[int]:
    """The days, the first being 1, after whose close the row asks for its one fund whole."""
    bars = []
    for n, close in enumerate(closes):
        price = Decimal(str(close))
        bars.append(Bar(date(2019, 1, 1) + timedelta(n), price, price, price, price, 1000))
    wants = card_rows.one("g2127").asked([bars], tuple(bar.day for bar in bars))[:, 0].tolist()
    assert set(wants) <= {0.0, 1.0}
    return [n for n, share in enumerate(wants, 1) if share]


def test_a_dip_in_a_rising_long_trend_is_bought_and_sold_as_the_pages_long_half_says() -> None:
    """The page's three runs, long half alone, then the ties and the history it needs."""
    assert "g2127" in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the page"
    row = card_rows.one("g2127")
    assert (row.lines, row.reads, row.fill) == (("SPY",), ("SPY",), "next_open")
    assert LONG_TREND_DIP_BLOCKS.items() <= blocks.BLOCKS.items(), "its parts never joined the list"
    assert _held([*RISE, *FIRST]) == [*range(132, 136), 138, 139, *range(141, 157)]
    assert _held([*RISE[:126], *SECOND]) == list(range(127, 142))
    assert _held([*FALL, *THIRD]) == []  #: his short side is never taken
    dip = [*[110.0] * 14, 108]
    assert _held([*[100.0] * 111, *dip]) == [126]  #: the 126th close, the first that can buy
    assert _held([*[100.0] * 110, *dip]) == []  #: yesterday's long average not yet known
    assert _held([100.0] * 200) == []  #: on both averages exactly, neither rising
    assert _held([107.0, *[100.0] * 110, *dip]) == [126]  #: the long average rises by a hair
    assert _held([108.0, *[100.0] * 110, *dip]) == []  #: level, not rising
