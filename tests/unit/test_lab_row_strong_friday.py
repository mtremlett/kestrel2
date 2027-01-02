"""g2207's page: a Friday up one per cent or more is bought at its close until the next close."""

from datetime import date
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_strong_friday import STRONG_FRIDAY_BLOCKS


def _held(closes: dict[date, float]) -> list[date]:
    """The days after whose closes the row is in."""
    prices = {day: Decimal(str(c)) for day, c in closes.items()}
    bars = [Bar(day, p, p, p, p, 1000) for day, p in prices.items()]
    wants = card_rows.one("g2207").asked([bars], tuple(closes))[:, 0]
    return [day for day, want in zip(closes, wants, strict=True) if want]


def _september(*closes: float) -> dict[date, float]:
    """Closes from Thursday 12 September 2024 on, a session each."""
    days = [date(2024, 9, d) for d in (12, 13, 16, 17, 18, 19, 20, 23, 24)]
    return dict(zip(days, closes, strict=False))


def test_a_friday_up_one_per_cent_is_bought_and_sold_at_the_next_close() -> None:
    """The page's weeks, a level one per cent, other days as strong, and shut days."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert "g2207" in names, "page with no row: g2207"
    assert STRONG_FRIDAY_BLOCKS.keys() <= own_parts().keys(), "the one list lacks a part"
    row = card_rows.one("g2207")
    assert (row.lines, row.fill) == (("SPY",), "same_close")
    friday = date(2024, 9, 13)
    assert _held(_september(5000, 5060, 5070, 5080)) == [friday]
    assert _held(_september(5000, 5050, 4900, 4800)) == [friday]  #: one per cent exactly
    assert _held(_september(5000, 5049.5, 5070, 5080)) == []
    assert _held(_september(5000, 4940, 4950, 4960)) == []
    each_day = _september(5000, 5000, 5100, 5202, 5307, 5414, 5414, 5523, 5634)
    assert _held(each_day) == []  #: every other weekday as strong
    second = _september(5000, 5060, 5070, 5080, 5090, 5100, 5160, 5170, 5180)
    assert _held(second) == [friday, date(2024, 9, 20)]
    monday_shut: dict[date, float] = {
        date(2024, 8, 29): 5000,
        date(2024, 8, 30): 5060,
        date(2024, 9, 3): 5070,
    }
    assert _held(monday_shut) == [date(2024, 8, 30)]
    friday_shut: dict[date, float] = {
        date(2024, 3, 27): 5000,
        date(2024, 3, 28): 5060,
        date(2024, 4, 1): 5150,
    }
    assert _held(friday_shut) == []
