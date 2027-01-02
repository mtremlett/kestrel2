"""QQQ held while its plain average of 80 closes rises, and sold as it falls."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own_average_turn import AVERAGE_TURN_BLOCKS

NAME = "kaufman_single_trend_ma"


def _held(closes: list[int]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in."""
    bars = []
    for n, whole in enumerate(closes):
        close = Decimal(whole)
        bars.append(Bar(date(2018, 1, 1) + timedelta(n), close, close + 1, close - 1, close, 1000))
    wants = card_rows.one(NAME).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_qqq_is_held_while_its_eighty_day_average_rises_and_sold_as_it_falls() -> None:
    """One higher close among level ones lifts the average as it comes, and lowers it as it
    leaves, eighty days later."""
    assert NAME in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the sheet"
    assert list(AVERAGE_TURN_BLOCKS) == ["average_rises", "average_falls"]
    row = card_rows.one(NAME)
    assert (row.lines, row.fill, row.says["prices"]) == (("QQQ",), "next_open", "as_traded")
    flat = [100]
    held = _held([*flat * 80, 101, *flat * 90])
    assert held == list(range(81, 161)), "in on the rise, kept while level, out as it leaves"
    assert _held([*flat * 79, 101, *flat * 20]) == [], "day 80 has no average before it"
    assert _held([*flat * 80, 99, 99, 101]) == [83], "a fall buys nothing, the first rise does"
    assert _held([*flat * 80, 103, 102, 101, 99]) == [81, 82, 83], "closes may fall as it rises"
    assert _held(flat * 200) == [], "an average that stands still buys nothing"
