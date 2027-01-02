"""g289's page in our form: the MACD line over its signal line, long or out, 12, 26 and 9."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_macd_signal import MACD_SIGNAL_BLOCKS

FUNDS = {"g289-SPY": "SPY", "g289-QQQ": "QQQ"}  #: each row and its one fund
CALM = [100] * 40  #: the line and its signal both stand at nothing
#: closes on which any one of the three lengths, a day longer or shorter in the buy or in the sale,
#: or averages begun on the first close, gives other days
WALK = [
    *[99, 100, 102, 101, 102, 101, 100, 101, 102, 103, 102, 104, 104, 102, 103, 102],
    *[101, 102, 101, 100, 99, 100, 101, 102, 102, 103, 104, 103, 102, 101, 100, 101],
    *[100, 98, 96, 97, 95, 96, 97, 98, 97, 98, 96, 97, 95, 97, 98, 97],
    *[95, 96, 94, 95, 96, 95, 93, 95, 95, 97, 96, 98, 99, 101, 99, 97],
    *[98, 96, 95, 96, 97, 98, 100, 101, 100, 99, 100, 102, 103, 101, 101, 103],
]


def _held(name: str, closes: list[int]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    bars = [
        Bar(date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5), c, c, c, c, 1000)
        for n, c in enumerate(map(Decimal, closes))
    ]
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_a_macd_line_going_over_its_signal_is_held_until_it_is_under_it() -> None:
    """The page's three cases, then a walk that no other length and no other start answers."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    assert MACD_SIGNAL_BLOCKS.items() <= blocks.BLOCKS.items(), "its parts never joined the list"
    for name, fund in FUNDS.items():
        row = card_rows.one(name)
        assert (row.lines, row.reads, row.fill) == ((fund,), (fund,), "next_open")
        turn = [101, 102, 103, 104, 104, 104, 104, 103, 102, 101, 100]
        assert _held(name, [*CALM, *turn]) == list(range(41, 51))
        assert _held(name, [*CALM, 99, 98, *[97] * 9]) == []  #: under it to the end
        assert _held(name, [*[100] * 30, *range(101, 116)]) == []  #: over from its first day
        assert _held(name, WALK) == [47, 48, 50, *range(57, 68), *range(69, 81)]
