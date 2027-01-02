"""TRIX on SPY: in as it crosses over its 3 day average, out as it crosses under."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own_crossings import CROSSING_BLOCKS

NAME = "kaufman_trix_signal"


def _held(closes: list[int]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in."""
    high, low = Decimal(105), Decimal(95)
    bars = [
        Bar(date(2018, 1, 1) + timedelta(n), Decimal(close), high, low, Decimal(close), 1000)
        for n, close in enumerate(closes)
    ]
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_spy_is_bought_as_trix_crosses_over_its_signal_and_sold_as_it_crosses_under() -> None:
    """Closes of 100, then of 101: the change of the third smoothing swells, then fades."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    assert set(["trix_crosses_over_signal", "trix_crosses_under_signal"]) <= CROSSING_BLOCKS.keys()
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("SPY",), "next_open", "as_traded")
    flat, up = [100], [101]
    held = _held([*flat * 30, *up * 60])
    assert held == list(range(31, 37)), "in at the rise, out as the change fades"
    assert _held([*flat * 19, *up * 60]) == list(range(20, 26)), "both are first known on day 19"
    assert _held([*flat * 18, *up * 60]) == [], "over when both are first known is no crossing"
    assert _held(flat * 60) == [], "two that are equal have not crossed"
