"""g3403's page: the staples fund bought as its two-week RSI falls under 15, sold over 20."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_rsi_falls import RSI_PASS_BLOCKS

Week = float | tuple[float, ...]  #: one close all week, or the five days' own

START = date(2018, 1, 8)  #: a Monday, so day 5 is the first Friday
PAGE = [100, 101, 102, 101, 99]  #: the page's weeks before its buy, RSI last at 16.67
OURS = [100, 101, 100]  #: RSI at 50, so the fourth week alone picks the side of 15


def _bars(weeks: list[Week], shut: int = 0) -> list[Bar]:
    """Five weekday bars a week, the days counted from 1; the `shut` one is left out."""
    closes = [c for week in weeks for c in (week if isinstance(week, tuple) else (week,) * 5)]
    prices = [Decimal(str(close)) for close in closes]
    return [
        Bar(START + timedelta(n // 5 * 7 + n % 5), p, p, p, p, 1000)
        for n, p in enumerate(prices)
        if n + 1 != shut
    ]


def _held(weeks: list[Week], shut: int = 0) -> list[int]:
    """The weekdays, the first being 1, after whose closes the row is in."""
    bars = _bars(weeks, shut)
    wants = card_rows.one("g3403").asked([bars], tuple(bar.day for bar in bars))[:, 0]
    gone = [(bar.day - START).days for bar, want in zip(bars, wants, strict=True) if want]
    return [days // 7 * 5 + days % 7 + 1 for days in gone]


def test_staples_are_bought_as_the_weekly_rsi_falls_under_15_and_sold_as_it_climbs_over_20() -> (
    None
):
    """The page's cases as five-day weeks, and closes a hair either side of 15 and of 20."""
    assert (card_rows.CARDS / "g3403.toml").exists(), "the page g3403 has no row"
    assert RSI_PASS_BLOCKS.items() <= blocks.BLOCKS.items(), "its parts never joined the list"
    row = card_rows.one("g3403")
    assert (row.lines, row.fill) == (("XLP",), "same_close")
    assert _held([*PAGE, 98, 98.2, 99.5, 100, 99]) == [*range(30, 35)]
    assert _held([*PAGE, 98, 98.12, 97.12, 98.12]) == [*range(30, 45)], "bought once, not twice"
    assert _held([100, 99, 98, 97, 97]) == [], "the first RSI has no week before it"
    assert _held([100, 100, 100, 99, 99]) == [], "no close has moved, so no RSI is known"
    assert _held([*PAGE, 98, 98.2, 99.5], shut=30) == [*range(31, 35)], "known on the Monday"
    assert _held([*PAGE, (99, 99, 97, 99, 99), 99]) == [], "a week not over gives no close"
    assert _held([*OURS, 97.77, 98.5]) == [], "RSI 15.5 is not under 15"
    assert _held([*OURS, 97.55, 97.68, 97.6]) == [*range(20, 25)], "RSI 20.5 is over 20"
    assert _held([*OURS, 97.55, 97.66, 98.5]) == [*range(20, 30)], "RSI 19.6 is not over 20"
