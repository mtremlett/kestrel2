"""g2163's page in our form: SPY bought on a quiet day after a wide day down, held five days."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_wide_then_narrow import WIDE_THEN_NARROW_BLOCKS as PART

Day = tuple[float, float, float]  #: a day's high, low and close
QUIET: list[Day] = [(101, 99, 100)] * 6
WIDE, NARROW = (100.5, 96.5, 97.0), (97.5, 96.5, 97.2)


def _held(days: list[Day]) -> list[int]:
    """The days, the first being 1, after whose close the row holds its one fund whole."""
    bars = []
    for n, day in enumerate(days):
        high, low, close = (Decimal(str(price)) for price in day)
        bars.append(Bar(date(2019, 1, 1) + timedelta(n), close, high, low, close, 1000))
    wants = card_rows.one("g2163").asked([bars], tuple(bar.day for bar in bars))[:, 0].tolist()
    assert set(wants) <= {0.0, 1.0}
    return [n for n, share in enumerate(wants, 1) if share]


def test_the_narrowest_day_after_the_widest_down_day_is_bought_and_sold_five_days_on() -> None:
    """The page's cases: a signal while held is ignored, a tie or a wide day up buys nothing."""
    assert PART.items() <= blocks.BLOCKS.items(), "its part never joined the one list"
    assert "g2163" in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the page"
    row = card_rows.one("g2163")
    assert (row.lines, row.reads, row.fill) == (("SPY",), ("SPY",), "same_close")
    bought = [*QUIET, WIDE, NARROW]
    again: list[Day] = [(98.5, 93.5, 94.0), (94.4, 93.9, 94.2)]
    calm: list[Day] = [(95.0, 94.0, 94.5), (95.5, 94.3, 95.0), (96.0, 94.6, 95.5)]
    assert _held([*bought, *again, *calm, calm[-1]]) == [8, 9, 10, 11, 12]
    assert _held([*QUIET, WIDE, (98.5, 96.0, 97.2)]) == []
    assert _held([*QUIET, WIDE, (98.4, 96.4, 97.2)]) == []
    assert _held([*QUIET, (100.0, 98.2, 98.6), (98.9, 97.9, 98.5)]) == []
    assert _held([*QUIET, (104.5, 100.5, 104.0), (104.5, 103.5, 104.2)]) == []
    assert _held(bought[1:]) == []
