"""g1968's page: in as the 8-week average stands 3% over the 40-week one, out 3% under it."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_weekly_band import WEEKLY_BAND_BLOCKS

FUNDS = {"g1968-SPY": "SPY", "g1968-QQQ": "QQQ"}  #: each row and its one fund
START = date(2014, 1, 6)  #: a Monday, so day 5 is the first Friday
#: the page's: 40 weeks at 100, twelve up by 2 to 124, fifteen down by 4 to 64
PAGE = [100.0] * 40 + [100.0 + 2 * n for n in range(1, 13)] + [120.0 - 4 * n for n in range(15)]
AGAIN = [64.0 + 4 * n for n in range(30)]  #: its second case, going on from the first
LOW, HIGH = [79.4] * 32, [80.6] * 32  #: eight weeks on, at 82.4 or 77.6, the band is touched


def _held(name: str, weeks: list[float], midweek: float | None = None) -> list[int]:
    """The weeks, the first being 1, after whose Friday closes the row is in; the four days before
    each Friday close at `midweek` where it is given, else as the Friday."""
    bars = []
    for n in range(5 * len(weeks)):
        close = weeks[n // 5] if midweek is None or n % 5 == 4 else midweek
        day, price = START + timedelta(n // 5 * 7 + n % 5), Decimal(str(close))
        bars.append(Bar(day, price, price, price, price, 1000))
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n // 5 + 1 for n, want in enumerate(wants) if want and n % 5 == 4]


def test_the_weekly_average_is_bought_3_per_cent_over_and_sold_3_per_cent_under() -> None:
    """The page's worked cases as five-day weeks, and closes a hair either side of each band."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"the page g1968 has no row: {sorted(FUNDS.keys() - names)}"
    assert WEEKLY_BAND_BLOCKS.items() <= blocks.BLOCKS.items(), "its parts never joined"
    for name, fund in FUNDS.items():
        row = card_rows.one(name)
        assert (row.lines, row.fill) == ((fund,), "next_open")
        assert _held(name, PAGE) == [*range(46, 62)], "in at week 46's close, out at week 62's"
        assert _held(name, [*PAGE, *AGAIN]) == [*range(46, 62), *range(81, 98)]
        assert _held(name, PAGE, midweek=500) == [*range(46, 62)], "no day but the last is read"
        assert _held(name, [100.0] * 29 + [200.0] * 10) == [], "39 weeks make no average"
        assert _held(name, [*LOW, *[82.4] * 8]) == [], "on the upper band is not over it"
        assert _held(name, [*LOW, *[82.5] * 8]) == [40], "over it at the first reading is enough"
        held = [*LOW, *[82.5] * 8, *HIGH]
        assert _held(name, [*held, *[77.6] * 8]) == [*range(40, 81)], "on the lower band is held"
        assert _held(name, [*held, *[77.6] * 7, 77.5]) == [*range(40, 80)], "under it is sold"
