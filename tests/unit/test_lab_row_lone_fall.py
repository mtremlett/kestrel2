"""g725's page: a fall of 2 per cent in a day, none taken in the ten before, is held five days."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_lone_fall import LONE_FALL_BLOCKS

FLAT = [100.0] * 20


def _held(closes: list[float]) -> list[int]:
    """The days, the first being 1, after whose close the row is in."""
    bars = []
    for n, close in enumerate(closes):
        price = Decimal(str(close))
        bars.append(Bar(date(2018, 1, 1) + timedelta(n), price, price, price, price, 1000))
    wants = card_rows.one("g725").asked([bars], tuple(bar.day for bar in bars))[:, 0].tolist()
    return [n for n, share in enumerate(wants, 1) if share]


def test_a_two_per_cent_fall_is_held_five_days_and_not_bought_again_within_ten() -> None:
    """The page's four cases, the fall to a hair, and a later fall counted from the last taken."""
    assert LONE_FALL_BLOCKS.items() <= blocks.BLOCKS.items(), "its part never joined the one list"
    assert "g725" in {path.stem for path in card_rows.CARDS.glob("*.toml")}, "no row of the page"
    row = card_rows.one("g725")
    assert (row.lines, row.reads, row.fill) == (("SPY",), ("SPY",), "next_open")
    first = [21, 22, 23, 24, 25]
    twice = [97, 98, 99, 100, 100, 100, 100, 100, 97, 98, 99, 100, 100, 97, 97, 97]
    assert _held([*FLAT, *twice]) == [*first, 34, 35, 36], "day 29 is eight days after"
    assert _held([*FLAT, 98.1, 98.1]) == []
    assert _held([*FLAT, 98.01, 98.01]) == [], "a hair less than two per cent"
    assert _held([*FLAT, 98, 98]) == [21, 22], "two per cent exactly"
    assert _held([*FLAT, 97, *[99] * 9, 96, 99]) == first, "the tenth day after"
    assert _held([*FLAT, 97, *[99] * 10, 96, 99]) == [*first, 32, 33], "the eleventh"
    passed = [97, *[99] * 7, 96, 98, 98, 95]  #: a fall passed over on day 29 starts no new wait
    assert _held([*FLAT, *passed]) == [*first, 32]
