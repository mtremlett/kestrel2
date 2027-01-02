"""g723's page: in within 5 per cent of the year's high, out over 10 under it."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_near_high import NEAR_HIGH_BLOCKS

Shape = tuple[float, float, float, float, int]  #: open, high, low, close, volume

FUNDS = {"g723": "SPY"}  #: each row and its one fund


def _held(name: str, shapes: list[Shape]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    prices = [[Decimal(str(p)) for p in shape[:4]] for shape in shapes]
    bars = [
        Bar(date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5), o, h, low, c, shape[4])
        for n, ((o, h, low, c), shape) in enumerate(zip(prices, shapes, strict=True))
    ]
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def _flat(closes: list[float], around: float = 0) -> list[Shape]:
    """Bars opened at their closes, the high and low this far from them."""
    return [(c, round(c + around, 4), round(c - around, 4), c, 1000) for c in closes]


def test_the_near_high_switch_changes_on_the_days_its_page_names() -> None:
    """The page's own worked cases, and its near misses."""
    assert NEAR_HIGH_BLOCKS.keys() <= own_parts().keys(), "the one list says no near-high signal"
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    old = [(100, 106, 100, 100, 1000), *_flat([100.0] * 252)]
    for name, fund in FUNDS.items():
        assert (card_rows.one(name).lines, card_rows.one(name).fill) == ((fund,), "next_open")
        assert _held(name, _flat([*[100.0] * 252, 94, 95, 91, 89.9])) == [*range(252, 256)]
        assert _held(name, old) == [253]
