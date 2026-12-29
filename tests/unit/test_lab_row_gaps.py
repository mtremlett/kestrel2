"""g2066's page: two up gaps left unfilled at a 50-day high."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows

Shape = tuple[float, float, float, float, int]  #: open, high, low, close, volume

FUNDS = {"g2066": "SPY"}  #: each row and its one fund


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


def test_two_unfilled_gaps_at_a_fifty_day_high_are_bought_and_sold_three_closes_on() -> None:
    """The page's own worked cases, and its near misses."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    calm: Shape = (100, 100.5, 99.5, 100, 1000)
    one: Shape = (101, 101.7, 100.6, 101.5, 1000)
    two: Shape = (102, 102.7, 101.8, 102.5, 1000)
    rest = _flat([102.6, 102.8, 103.0], 0.3)
    gaps = [(n, n + 0.5, n - 0.3, n, 1000) for n in range(103, 107)]
    for name, fund in FUNDS.items():
        assert (card_rows.one(name).lines, card_rows.one(name).fill) == ((fund,), "same_close")
        assert _held(name, [*[calm] * 49, one, two, *rest]) == [51, 52, 53]
        assert _held(name, [*[calm] * 49, one, (102, 102.7, 101.4, 102.5, 1000), *rest]) == []
        assert _held(name, [*[calm] * 49, (101, 101.7, 99.9, 101.5, 1000), two, *rest]) == []
        tall = [*[calm] * 9, (110, 110.5, 109.5, 110, 1000), *[calm] * 39]
        assert _held(name, [*tall, one, two, *rest]) == []
        assert _held(name, [*[calm] * 47, one, two, *rest]) == []
        kept = _held(name, [*[calm] * 49, one, two, *gaps])
        assert kept[:3] == [51, 52, 53] and 54 not in kept
