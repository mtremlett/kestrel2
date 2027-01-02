"""g375's page: a 20-day high, sold under the chandelier."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_chandelier import CHANDELIER_BLOCKS

Shape = tuple[float, float, float, float, int]  #: open, high, low, close, volume

FUNDS = {"g375": "SPY"}  #: each row and its one fund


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


def _carried(before: float, closes: list[float]) -> list[Shape]:
    """Each open the close before, the high 1 over and the low 1 under the outer of the two."""
    out: list[Shape] = []
    for close in closes:
        out.append((before, max(before, close) + 1, min(before, close) - 1, close, 1000))
        before = close
    return out


def test_the_chandelier_exit_sells_on_the_day_its_page_works_out() -> None:
    """The page's own worked cases, and its near misses."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    assert own_parts()["under_chandelier"] is CHANDELIER_BLOCKS["under_chandelier"]
    flat: Shape = (100, 101, 99, 100, 1000)
    fall = _carried(100, [101, 101.5, 104, 106, 108, 106, 103, 101, 99])
    for name, fund in FUNDS.items():
        assert (card_rows.one(name).lines, card_rows.one(name).fill) == ((fund,), "next_open")
        assert _held(name, [*[flat] * 30, *fall]) == [*range(33, 39)]
        assert _held(name, [*[flat] * 20, *_carried(100, [104])]) == [21]
