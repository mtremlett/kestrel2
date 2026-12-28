"""g590's page: a high that clears the open by 1.8 average down-day swings."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_down_swing import DOWN_SWING_BLOCKS

Shape = tuple[float, float, float, float, int]  #: open, high, low, close, volume

FUNDS = {"g590-SPY": "SPY", "g590-QQQ": "QQQ", "g590-IWM": "IWM"}  #: each row and its one fund


def _d(price: float) -> Decimal:
    """A price as the store holds it."""
    return Decimal(str(price))


def _held(name: str, shapes: list[Shape]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    bars = [
        Bar(date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5), _d(o), _d(h), _d(lo), _d(c), v)
        for n, (o, h, lo, c, v) in enumerate(shapes)
    ]
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_the_down_day_swing_buys_and_sells_on_the_bars_its_page_works_out() -> None:
    """The page's own worked cases, and its near misses."""
    assert DOWN_SWING_BLOCKS.items() <= blocks.BLOCKS.items(), "its parts never joined the one list"
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    still: Shape = (100, 100, 100, 100, 1000)
    lead: list[Shape] = [
        (100, 102, 97, 98, 1000),
        (98, 98.5, 97.5, 98.4, 1000),
        (99, 101, 96, 97, 1000),
        (97, 97.4, 96.5, 97.3, 1000),
        (98, 100, 95, 96, 1000),
        (96, 98, 93, 94, 1000),
    ]
    buy: Shape = (95, 99, 94, 98.5, 1000)
    after: list[Shape] = [(98, 98.6, 97, 97.5, 1000), (98.9, 99.2, 98, 98.5, 1000)]
    for name, fund in FUNDS.items():
        assert (card_rows.one(name).lines, card_rows.one(name).fill) == ((fund,), "next_open")
        assert _held(name, [*[still] * 6, *lead, buy, *after]) == [13, 14]
        assert _held(name, [*[still] * 6, *lead, (95, 98, 94, 97.5, 1000)]) == []
        assert _held(name, [*[still] * 7, *lead[1:], buy, *after[:1]]) == []
