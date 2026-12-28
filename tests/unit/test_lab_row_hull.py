"""g1355's page: the 20-day Hull average, bought on its turn up and sold on its turn down."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_hull import HULL_BLOCKS

Shape = tuple[float, float, float, float, int]  #: open, high, low, close, volume

FUNDS = {"g1355-SPY": "SPY", "g1355-QQQ": "QQQ", "g1355-IWM": "IWM"}  #: each row and its one fund


def _held(name: str, shapes: list[Shape]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    bars = [
        Bar(date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5), *(Decimal(str(p)) for p in ohlc), v)
        for n, (*ohlc, v) in enumerate(shapes)
    ]
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def _flat(closes: list[float], around: float = 0) -> list[Shape]:
    """Bars opened at their closes, the high and low this far from them."""
    return [(c, round(c + around, 4), round(c - around, 4), c, 1000) for c in closes]


def test_the_hull_average_is_bought_on_its_turn_up_and_sold_on_its_turn_down() -> None:
    """The page's own worked cases, and its near misses."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    assert HULL_BLOCKS.keys() <= own_parts().keys(), "the one list says no Hull signal"
    turns = [100 - 0.5 * n for n in range(26)] + [88.5 + n for n in range(8)]
    turns += [94.5 - n for n in range(7)]
    for name, fund in FUNDS.items():
        assert (card_rows.one(name).lines, card_rows.one(name).fill) == ((fund,), "next_open")
        assert _held(name, _flat(turns)) == [*range(29, 38)]
        assert _held(name, _flat([100.0 + n for n in range(60)])) == []
        assert _held(name, _flat([100.0] * 60)) == []
