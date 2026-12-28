"""g325's page: gold, silver and oil bought under a band and sold back at the average."""

from datetime import date, timedelta
from decimal import Decimal
from statistics import fmean, pstdev

from desk.store import Bar
from lab import card_rows

Shape = tuple[float, float, float, float, int]  #: open, high, low, close, volume

ROWS = {"g325-GLD": ("GLD", 50, 1.5), "g325-SLV": ("SLV", 30, 1.5), "g325-USO": ("USO", 50, 2)}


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


def test_each_commodity_fund_is_bought_under_its_own_band_and_sold_over_its_average() -> None:
    """The page's rule on finished bars in our settings, and its near misses."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert ROWS.keys() <= names, f"pages with no row: {sorted(ROWS.keys() - names)}"
    for name, (fund, n_days, wide) in ROWS.items():
        row = card_rows.one(name)
        assert (row.lines, row.reads, row.fill) == ((fund,), (fund,), "next_open")
        even = [99.0 if n % 2 else 101.0 for n in range(n_days - 1)]

        def score(last: float, before: list[float] = even) -> float:
            """How many deviations the last of the window's closes is from its mean."""
            return (last - fmean([*before, last])) / pstdev([*before, last])

        under = next(100 - n / 100 for n in range(1000) if score(100 - n / 100) < -wide)
        assert _held(name, _flat([*even, under, under])) == [n_days, n_days + 1]
        assert _held(name, _flat([*even, round(under + 0.01, 2)])) == []
        assert _held(name, _flat([*even[1:], under - 5])) == []
        assert _held(name, _flat([90, 110, *even, under])) == [n_days + 2]
        window = [*even, under][1:]
        over = next(100 - n / 100 for n in range(200, -200, -1) if score(100 - n / 100, window) > 0)
        assert _held(name, _flat([*even, under, over, over])) == [n_days]
        assert _held(name, _flat([*even, under, round(over - 0.02, 2)])) == [n_days, n_days + 1]
