"""g205's page: in after a 20 per cent rise from the trough, out after a 15 per cent fall."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_bull_bear import BULL_BEAR_BLOCKS

Shape = tuple[float, float, float, float, int]  #: open, high, low, close, volume

FUNDS = {"g205": "SPY"}  #: each row and its one fund


def _d(price: float) -> Decimal:
    """A price as the store keeps it."""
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


def test_the_filter_is_in_after_a_fifth_up_and_out_after_fifteen_per_cent_down() -> None:
    """The page's worked cases on finished bars, and its near misses."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    assert BULL_BEAR_BLOCKS.keys() <= own_parts().keys(), "the one list says no bull or bear part"
    for name, fund in FUNDS.items():
        assert (card_rows.one(name).lines, card_rows.one(name).fill) == ((fund,), "next_open")
        rule = card_rows.one(name).rule
        assert rule and rule.params["exit"] == rule.params["entry"]
        falls = [100, 101, 102, 103, 90, 87.5, 80, 95.6, 81, 96.1, 96.2]
        assert _held(name, _flat(falls)) == [4, 5, 10, 11]
        assert _held(name, _flat([97, 98, 99, 100, 85.5, 101, 85.8, 102.7, 103])) == [4, 5, 6, 9]
        assert _held(name, _flat([100, 101, 102, 103, 120, 103, 101.9])) == [4, 5, 6]
        assert _held(name, _flat([100, 99, 98, 97, 116, 116.5])) == [6]
        assert _held(name, _flat([100, 101, 100, 102, 99, 98, 97, 103])) == []
