"""The volume-weighted MACD on SPY: in as it crosses over its signal, out as it crosses back."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_volume_macd import VOLUME_MACD_BLOCKS

NAME = "kaufman_vwmacd"


def _held(closes: list[int], volumes: dict[int, int]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in."""
    high, low = Decimal(105), Decimal(95)
    bars = [
        Bar(date(2018, 1, 1) + timedelta(n), close, high, low, close, volumes.get(n + 1, 1000))
        for n, close in enumerate(map(Decimal, closes))
    ]
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_spy_is_bought_as_the_volume_line_crosses_over_its_signal_and_sold_under_it() -> None:
    """Closes of 100, then of 101, on even volume, on three times it and on none."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    assert VOLUME_MACD_BLOCKS.keys() <= own_parts().keys(), "the one list lacks its parts"
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("SPY",), "next_open", "as_traded")
    flat, up = [100], [101]
    held = _held([*flat * 40, *up * 60], {})
    assert held == list(range(41, 56)), "in at the rise, out as the line falls under its signal"
    heavy = _held([*flat * 40, *up * 60], dict.fromkeys(range(41, 101), 3000))
    assert heavy == list(range(41, 53)), "three times the volume sells three days sooner"
    assert _held([*flat * 40, *up, *flat * 30], {41: 0}) == [], "a rise on no volume moves nothing"
    assert _held([*flat * 34, *up * 60], {}) == list(range(35, 50)), "both are known on day 34"
    assert _held([*flat * 33, *up * 60], {}) == [], "over when first known is no crossing"
