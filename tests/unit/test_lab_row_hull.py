"""g1355's page: our 20-day Hull average, bought on its turn up, sold on its turn down."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_hull import HULL_BLOCKS

FUNDS = {"g1355-SPY": "SPY", "g1355-QQQ": "QQQ", "g1355-IWM": "IWM"}  #: each row and its fund


def _held(name: str, closes: list[float]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; each open the close before."""
    bars = []
    for n, c in enumerate(closes):
        o = Decimal(str(closes[n - 1] if n else c))
        day = date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5)
        close = Decimal(str(c))
        bars.append(Bar(day, o, max(o, close), min(o, close), close, 1000))
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_the_hull_rows_hold_from_the_turn_up_to_the_turn_down_their_page_works_out() -> None:
    """The page's fall, rise and fall, and its two fresh cases, on each fund's row."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    assert HULL_BLOCKS.items() <= blocks.BLOCKS.items(), "its parts never joined the list"
    page = [100 - 0.5 * n for n in range(26)]
    page += [87.5 + n for n in range(1, 9)] + [95.5 - n for n in range(1, 8)]
    for name, fund in FUNDS.items():
        assert (card_rows.one(name).lines, card_rows.one(name).fill) == ((fund,), "next_open")
        assert _held(name, page) == list(range(29, 38))
        assert _held(name, [99.0 + n for n in range(1, 61)]) == []
        assert _held(name, [100.0] * 60) == []
