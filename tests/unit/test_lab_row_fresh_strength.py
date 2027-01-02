"""g446's page: an RSI over 60 above the 50-day average, bought on its first day alone."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_fresh_strength import FRESH_STRENGTH_BLOCKS

Shape = tuple[float, float, float, float, int]  #: open, high, low, close, volume

FUNDS = {"g446-SPY": "SPY", "g446-QQQ": "QQQ", "g446-IWM": "IWM"}  #: each row and its one fund


def _d(price: float) -> Decimal:
    """A price as the desk holds it."""
    return Decimal(str(price))


def _held(name: str, shapes: list[Shape]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    bars = [
        Bar(date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5), _d(o), _d(h), _d(lo), _d(c), v)
        for n, (o, h, lo, c, v) in enumerate(shapes)
    ]
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def _flat(closes: list[float], around: float = 0) -> list[Shape]:
    """Bars opened at their closes, the high and low this far from them."""
    return [(c, round(c + around, 4), round(c - around, 4), c, 1000) for c in closes]


def test_strength_is_bought_on_its_first_day_alone_as_its_page_works_out() -> None:
    """The page's own worked cases, and its near misses."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    assert FRESH_STRENGTH_BLOCKS.items() <= blocks.BLOCKS.items(), "the one list says no signal"
    for name, fund in FUNDS.items():
        assert (card_rows.one(name).lines, card_rows.one(name).fill) == ((fund,), "next_open")
        calm = [100.0] * 125
        assert _held(name, _flat([*calm, 99, 102, 102, 100.3])) == [127, 128]
        assert _held(name, _flat([*calm, 99, *[100.2] * 20])) == []
        assert _held(name, _flat([*calm, 99, 102, 112, 107])) == [127, 128]
        assert _held(name, _flat([*[100.0] * 100, *[90.0] * 25, 94])) == []
        assert _held(name, _flat([*[100.0] * 115, 99, *[102.0] * 19])) == []
