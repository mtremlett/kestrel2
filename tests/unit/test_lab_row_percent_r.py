"""g594's page: %R of 14 days crossing up over -80 is bought, and crossing up over -20 is sold."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_percent_r import PERCENT_R_BLOCKS

FUNDS = {"g594-SPY": "SPY", "g594-QQQ": "QQQ"}  #: each row and its fund
LOW = [92.0] * 14  #: closes a tenth up the page's range of 90 to 110, a %R of -90


def _held(name: str, closes: list[float], tops: dict[int, int] | None = None) -> list[int]:
    """The days, the first being 1, after whose close the row is in; each high 110 but those told,
    each low 90."""
    bars = []
    for n, close in enumerate(closes, 1):
        price, top = Decimal(str(close)), Decimal((tops or {}).get(n, 110))
        bars.append(Bar(date(2018, 1, 1) + timedelta(n), price, top, Decimal(90), price, 1000))
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0].tolist()
    return [n for n, share in enumerate(wants, 1) if share]


def test_percent_r_crossing_up_over_80_is_held_until_it_crosses_up_over_20() -> None:
    """The page's cases, the two levels to a hair, and the 14 days of the buy and of the sale."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    assert PERCENT_R_BLOCKS.items() <= own_parts().items(), "its parts never joined the list"
    for name, fund in FUNDS.items():
        row = card_rows.one(name)
        assert (row.lines, row.reads, row.fill) == ((fund,), (fund,), "next_open")
        assert _held(name, [*LOW, 100, 107]) == [15]
        assert _held(name, [*LOW, 92]) == [], "a low level is no cross"
        assert _held(name, [*LOW, 100, 105, 104]) == [15, 16, 17]
        assert _held(name, [100.0] * 15) == [], "over the line on both days"
        assert _held(name, [*LOW, 107, 108]) == [15, 16], "over the top line before it was held"
        assert _held(name, [*LOW, 94, 94.1]) == [16], "on the line is not over it"
        assert _held(name, [*LOW, 100, 106, 106.1]) == [15, 16], "on the top line sells nothing"
        assert _held(name, [*LOW[1:], 100]) == [], "no reading the day before"
        assert _held(name, [*LOW, 100, 107, 107, 107], {4: 130}) == [15, 16, 17]
        one, days = Decimal(100), [date(2018, 1, n) for n in range(1, 17)]
        flat = [Bar(day, one, one, one, one, 1000) for day in days]
        assert not row.asked([flat], tuple(bar.day for bar in flat)).any(), "a day with no range"
