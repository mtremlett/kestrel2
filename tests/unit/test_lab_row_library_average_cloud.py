"""SPY held from the cloud of averages turning green until it turns red, 26 days after the fact."""

from collections.abc import Mapping
from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_average_cloud import AVERAGE_CLOUD_BLOCKS

NAME = "kaufman_ichimoku_cloud"


def _held(closes: list[int], high: Mapping[int, int], low: Mapping[int, int]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; a day's range is 1 each way
    unless `high` or `low` says otherwise."""
    bars = []
    for n, close in enumerate(closes, 1):
        top, bottom = Decimal(high.get(n, close + 1)), Decimal(low.get(n, close - 1))
        day = date(2018, 1, 1) + timedelta(n)
        bars.append(Bar(day, Decimal(close), top, bottom, Decimal(close), 1000))
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_spy_is_bought_as_the_cloud_of_averages_turns_green_and_sold_as_it_turns_red() -> None:
    """One high day weighs most in the 9 day line, then alike in both edges, then in the 52."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    assert AVERAGE_CLOUD_BLOCKS.items() <= own_parts().items(), "the walk must find the parts"
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("SPY",), "next_open", "as_traded")
    flat = [100] * 200
    assert _held(flat, {101: 130}, {}) == list(range(127, 153)), "in 26 days on, out at 26 more"
    assert _held(flat[:170], {101: 130}, {109: 89}) == list(range(127, 136)), "9 days, no more"
    assert _held([100] * 52 + [110] * 40, {}, {}) == list(range(79, 93)), "known from day 78"
    assert _held([100] * 51 + [110] * 40, {}, {}) == [], "already green when first known"
    rise = [100 + n for n in range(90)]
    assert _held([*rise, 190, 191, 192], {}, {}) == [], "over a green cloud all along"
    assert _held([*rise, 10, 191, 192], {}, {}) == [92, 93], "under it, then over it"
    assert _held([100] * 120, {}, {}) == [], "edges that are equal have no colour"
