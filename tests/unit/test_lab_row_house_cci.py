"""g612's page: the house CCI bought on a fall through minus 100, sold over plus 100."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows

FUNDS = {"g612-SPY": "SPY", "g612-QQQ": "QQQ", "g612-IWM": "IWM"}  #: each row and its one fund


def _held(name: str, closes: list[float]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; high = low = close."""
    prices = [Decimal(str(c)) for c in closes]
    bars = [
        Bar(date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5), p, p, p, p, 1000)
        for n, p in enumerate(prices)
    ]
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_the_house_cci_rows_buy_and_sell_on_the_bars_their_page_works_out() -> None:
    """The page's three worked cases, on each fund's row."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    swing = [100.0 + 2 * (n % 2) for n in range(125)]
    for name, fund in FUNDS.items():
        assert (card_rows.one(name).lines, card_rows.one(name).fill) == ((fund,), "next_open")
        assert _held(name, [100.0] * 125 + [97, 97, 104]) == [126, 127]
        assert _held(name, [*swing, 99.6]) == []
        assert _held(name, [*swing, 99]) == [126]
        assert _held(name, [100.0] * 115 + [97.0] * 25) == []
