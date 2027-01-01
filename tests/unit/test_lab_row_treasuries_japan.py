"""RP109's page: long Treasuries held while Japanese shares' 5-week average is under their 30."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_averages_apart import AVERAGES_APART_BLOCKS

ROW, START = "RP109", date(2014, 1, 6)  #: a Monday, so day 5 is the first Friday
PAGE = [*[60.0] * 26, 59, 58, 58, 58, 59, 62, 64, 64, 64]


def _held(weeks: list[float], midweek: float | None = None) -> list[int]:
    """The weeks, the first being 1, after whose Friday closes the row is in; the four days before
    each Friday close at `midweek` where it is given, else as the Friday."""
    bars = []
    for n in range(5 * len(weeks)):
        close = weeks[n // 5] if midweek is None or n % 5 == 4 else midweek
        day, price = START + timedelta(n // 5 * 7 + n % 5), Decimal(str(close))
        bars.append(Bar(day, price, price, price, price, 1000))
    wants = card_rows.one(ROW).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n // 5 + 1 for n, want in enumerate(wants) if want and n % 5 == 4]


def test_long_treasuries_are_held_while_japanese_shares_trend_down_on_weekly_averages() -> None:
    """The page's worked cases as five-day weeks; the averages level buy nothing and sell."""
    assert ROW in {path.stem for path in card_rows.CARDS.glob("*.toml")}, f"no row: {ROW}"
    assert AVERAGES_APART_BLOCKS.items() <= blocks.BLOCKS.items(), "its parts never joined"
    row = card_rows.one(ROW)
    assert (row.lines, row.reads, row.fill, row.weekly) == (("TLT",), ("EWJ",), "next_open", True)
    assert row.says["prices"] == "as_traded", "his signal reads Japan's price, no dividend in it"
    assert _held(PAGE) == [30, 31, 32], "case A: in at week 30's close, out at week 33's"
    assert _held(PAGE, midweek=500) == [30, 31, 32], "no day but the week's last is read"
    assert _held([*[60.0] * 28, 50, 75]) == [], "case B: 29 weeks make no average"
    assert _held([*[50.0] * 25, 60, 60, 60, 60, 45]) == [], "case C: the average, not the close"
    assert _held([*[60.0] * 29, 59.5]) == [30], "case D: a hair under is under"
    assert _held([60.0] * 32) == [], "case H: level is not under"
    assert _held([*[60.0] * 25, 58, 60, 60, 60, 60, 60, 62]) == [30], "level again, it is sold"
