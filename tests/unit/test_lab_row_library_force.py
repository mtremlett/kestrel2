"""SPY held from its 13 day Force Index crossing over zero until it crosses under."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own_force import FORCE_BLOCKS

NAME = "kaufman_force_index"


def _held(closes: list[int], fell: int = 1000) -> list[int]:
    """The days, the first being 1, after whose closes the row is in, a fall on `fell` shares."""
    bars = []
    for n, close in enumerate(closes):
        price, last = Decimal(close), closes[n - 1] if n else close
        shares = fell if close < last else 1000
        day = date(2018, 1, 1) + timedelta(n)
        bars.append(Bar(day, price, price + 1, price - 1, price, shares))
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_spy_is_bought_as_smoothed_force_crosses_over_zero_and_sold_under_it() -> None:
    """A rise of 1 on 1,000 shares fades by a seventh a day; a fall takes its own part away."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("SPY",), "next_open", "as_traded")
    assert list(FORCE_BLOCKS) == ["force_crosses_over_zero", "force_crosses_under_zero"]
    low, high = [100], [101]
    five, four = low * 30 + high * 5 + low * 9, low * 30 + high * 4 + low * 9
    assert _held(five, fell=480) == list(range(31, 36)), "463 of the 1,000 are left: sold"
    assert _held(five, fell=450) == list(range(31, 45)), "463 outlive a fall on 450"
    assert _held(four, fell=530) == list(range(31, 44)), "540 outlive a fall on 530"
    assert _held(four, fell=550) == list(range(31, 35)), "540 do not outlive one on 550"
    assert _held(low * 14 + high * 5) == list(range(15, 20)), "known on day 14, crossed on 15"
    assert _held(low * 13 + high * 5) == [], "already over when first known is no crossing"
    assert _held(low * 40) == [], "a force of nothing buys nothing"
