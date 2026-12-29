"""g623's page: SPY back over its 21-day average inside a rise, held until under either average."""

from datetime import date, timedelta
from decimal import Decimal
from itertools import accumulate

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_dip_reclaim import DIP_RECLAIM_BLOCKS


def _held(closes: list[float]) -> list[int]:
    """The days, the first being 1, after whose close the row is in."""
    bars = []
    for n, close in enumerate(closes):
        price = Decimal(str(close))
        bars.append(Bar(date(2018, 1, 1) + timedelta(n), price, price, price, price, 1000))
    wants = card_rows.one("g623").asked([bars], tuple(bar.day for bar in bars))[:, 0].tolist()
    return [n for n, share in enumerate(wants, 1) if share]


def _walk(first: float, *steps: tuple[int, float]) -> list[float]:
    """Closes from `first`, each step so many days of so much."""
    return list(accumulate([first, *(move for days, move in steps for _ in range(days))]))


def test_a_close_back_over_the_21_day_average_in_a_rise_is_held_until_under_an_average() -> None:
    """The page's five cases, the first day a buy may be read, and each line to a penny."""
    assert "g623" in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the page"
    assert DIP_RECLAIM_BLOCKS.items() <= blocks.BLOCKS.items(), "the one list says no signal"
    row = card_rows.one("g623")
    assert (row.lines, row.reads, row.fill) == (("SPY",), ("SPY",), "next_open")
    dip = ((5, -2.5), (3, 3.0), (4, -3.0))
    assert _held(_walk(100, (120, 0.5), *dip)) == [129]
    assert _held(_walk(100, (100, 0.5), *dip)) == [], "inside the first 120 days"
    assert _held(_walk(200, (130, -0.5), (3, 3.0), (1, -6.0))) == [], "under the 100-day average"
    assert _held(_walk(100, (120, 0.5), (4, -2.5), (1, 15.0), (1, -15.0))) == [], "RSI over 65"
    assert _held([*[100.0] * 125, *[88.0] * 5, 99, 96.5, 96.5]) == [131]
    assert _held([*[100.0] * 118, 99, 100.1]) == [], "day 120"
    assert _held([*[100.0] * 119, 99, 100.1]) == [121]
    fell, down = [*[100.0] * 125, *[88.0] * 5], _walk(100, (120, 0.5), (5, -2.5))
    assert (_held([*fell, 98.85]), _held([*fell, 98.86])) == ([], [131]), "the 100-day line"
    assert (_held([*down, 153.87]), _held([*down, 153.88])) == ([], [127]), "the 21-day line"
    calm = down[:-1]
    assert (_held([*calm, 160.65]), _held([*calm, 160.66])) == ([126], []), "an RSI of 65"
    slow, fast = [*fell, 99], [*down, *_walk(150.5, (2, 3.0))]
    assert (_held([*slow, 98.86]), _held([*slow, 98.87])) == ([131], [131, 132])
    assert (_held([*fast, 153.82]), _held([*fast, 153.83])) == ([129], [129, 130])
