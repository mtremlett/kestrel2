"""g654's page: the old house code's Chaikin money flow over 0.10 above a 50-day average."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows

Shape = tuple[float, float, float, float, int]  #: open, high, low, close, volume
VOLUME = 1_000_000


def _held(shapes: list[Shape]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    bars = [
        Bar(
            date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5),
            Decimal(str(o)),
            Decimal(str(h)),
            Decimal(str(lo)),
            Decimal(str(c)),
            v,
        )
        for n, (o, h, lo, c, v) in enumerate(shapes)
    ]
    wants = card_rows.one("g654").asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def _bar(high: float, low: float, close: float) -> Shape:
    """A day opening at its close, of the page's volume."""
    return (close, high, low, close, VOLUME)


def test_the_money_flow_row_trades_on_the_days_its_page_works_out() -> None:
    """The page's five worked cases: a buy on day 133 sold on 141; closes low in the day buy
    nothing; the 6 per cent stop under the signal close sells the day after; under the 50-day
    average nothing is bought; a flat day leaves no money flow for 20 days."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert "g654" in names, "page g654 has no row"
    row = card_rows.one("g654")
    assert (row.lines, row.fill) == (("SPY",), "next_open")
    flat = [_bar(101, 99, 100)] * 130
    rise = [_bar(101 + i, 99.5 + i, 100.9 + i) for i in range(1, 11)]
    assert _held([*flat, *rise, _bar(110, 90, 99)]) == [*range(133, 141)]
    low = [_bar(102 + i, 99.5 + i, 100.2 + i) for i in range(1, 11)]
    assert _held([*flat, *low, _bar(110, 90, 99)]) == []
    climb = [_bar(c + 0.1, c - 1.1, c) for c in range(100, 221)]
    assert _held([*climb, _bar(220.1, 204.9, 205)]) == [121]
    fallen = [_bar(201, 199, 200)] * 100 + [_bar(101, 99, 100.9)] * 30
    assert _held(fallen) == []
    still = [_bar(c, c, c) if c == 209 else _bar(c + 0.1, c - 1.1, c) for c in range(100, 230)]
    assert _held(still) == [130]
