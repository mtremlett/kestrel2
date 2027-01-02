"""g2033's page: a day wholly under the day before it, held five sessions."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_gap_down import GAP_DOWN_BLOCKS

Shape = tuple[float, float, float, float, int]  #: open, high, low, close, volume

ROWS = {
    "g2033-SH": ("SH", "SPY"),
    "g2033-TBF": ("TBF", "TLT"),
}  #: each row, its fund and its signal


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


def test_a_gap_down_buys_the_inverse_fund_for_five_sessions() -> None:
    """The page's rule on finished bars in our settings, and its near misses."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert ROWS.keys() <= names, f"pages with no row: {sorted(ROWS.keys() - names)}"
    assert all(own_parts()[name] is spot for name, spot in GAP_DOWN_BLOCKS.items())
    for name, (fund, signal) in ROWS.items():
        row = card_rows.one(name)
        assert (row.lines, row.reads, row.fill) == ((fund,), (signal,), "next_open")
        said = (row.says["prices"], "inverse fund" in row.says["variant"])
        assert said == ("with_dividends", True)
        assert row.rule and row.rule.stop == "no_stop"
        lead = _flat([100.0] * 3, 1)
        gap: Shape = (98, 98.9, 97, 98, 1000)
        after = _flat([98.0] * 8, 1)
        assert _held(name, [*lead, gap, *after]) == [4, 5, 6, 7, 8]
        assert _held(name, [*lead, (98, 99, 97, 98, 1000), *after]) == []
        assert _held(name, [*lead, (103, 104, 101.5, 103, 1000), *_flat([103.0] * 3, 1)]) == []
        second = _flat([95.0] * 8, 1)
        assert _held(name, [*lead, gap, *after[:2], *second]) == [4, 5, 6, 7, 8]
        assert _held(name, [*lead, gap, *after[:4], *second]) == [4, 5, 6, 7, 8]
        assert _held(name, [*lead, gap, *after[:5], *second]) == [*range(4, 9), *range(10, 15)]
