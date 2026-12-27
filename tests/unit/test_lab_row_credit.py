"""g2402's page: a bond fund held while the S&P 500 stands over its 20-day average."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows

FUNDS = {"g2402-HYG": "HYG", "g2402-LQD": "LQD"}  #: each row and the one fund it holds


def test_the_bond_funds_are_held_on_the_days_the_index_stands_over_its_average() -> None:
    """SPY at 100 for 20 days, then 101, 102 and 99: held after days 21 and 22 alone."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    closes = [Decimal(c) for c in (*[100] * 20, 101, 102, 99)]
    bars = [Bar(date(2020, 1, 1) + timedelta(n), c, c, c, c, 1000) for n, c in enumerate(closes)]
    for name, fund in FUNDS.items():
        row = card_rows.one(name)
        assert (row.lines, row.reads, row.fill) == ((fund,), ("SPY",), "same_close")
        wants = row.asked([bars], tuple(bar.day for bar in bars))[:, 0].tolist()
        assert wants == [0.0] * 20 + [1.0, 1.0, 0.0], name
