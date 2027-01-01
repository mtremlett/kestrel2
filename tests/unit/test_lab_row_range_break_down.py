"""g2047's page, its selling side: a fifty-day range broken down, held ten sessions."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows

ROWS = {
    "g2047-SH": ("SH", "SPY"),
    "g2047-TBF": ("TBF", "TLT"),
}  #: each row, its fund and its signal


def _held(name: str, closes: list[float]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    bars = [
        Bar(date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5), c, c, c, c, 1000)
        for n, c in enumerate(Decimal(str(close)) for close in closes)
    ]
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_a_close_at_a_fifty_day_low_buys_the_inverse_fund_for_ten_sessions() -> None:
    """The page's rule on finished bars in our settings, and its near misses."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert ROWS.keys() <= names, f"pages with no row: {sorted(ROWS.keys() - names)}"
    for name, (fund, signal) in ROWS.items():
        row = card_rows.one(name)
        assert (row.lines, row.reads, row.fill) == ((fund,), (signal,), "next_open")
        assert "inverse fund" in str(row.says["variant"])
        lead, after = [101.0, *[100.0] * 49], [99.5] * 15
        assert _held(name, [*lead, 99, *after]) == [*range(51, 61)]
        assert _held(name, [*lead, 100.1, 99.5, *[99.6] * 14]) == [*range(52, 62)]
        assert _held(name, [*lead, 99, *[99.5] * 4, 98, *after]) == [*range(51, 61)]
        late = [*lead, 99, *[99.5] * 9]
        assert _held(name, [*late, 98, *after]) == [*range(51, 61)]
        assert _held(name, [*late, 99.5, 98, *after]) == [*range(51, 61), *range(62, 72)]
        assert _held(name, [98, *lead[1:], 99, 99.2]) == []
        assert _held(name, [98, *lead, 99, 99.5]) == [52, 53]
        assert _held(name, [*lead[:49], 99, 99.5]) == []
