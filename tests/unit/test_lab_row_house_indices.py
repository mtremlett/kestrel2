"""The old house code's stochastic RSI and money flow pages as rows, on their own worked cases."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_indices import INDEX_BLOCKS


def _held(name: str, rises: int, falls: int, again: int) -> list[int]:
    """The days, the first being 1, after whose closes the row is in: 100, then rises of 0.1,
    falls of 1 and rises of 1, each bar opened on the close before, half a point beyond both."""
    moves = [Decimal("0.1")] * rises + [Decimal(-1)] * falls + [Decimal(1)] * again
    closes = [Decimal(100)]
    for move in moves:
        closes.append(closes[-1] + move)
    half, bars = Decimal("0.5"), []
    for n, close in enumerate(closes):
        was = closes[max(0, n - 1)]
        day = date(2024, 1, 8) + timedelta(n // 5 * 7 + n % 5)
        bars.append(Bar(day, was, max(was, close) + half, min(was, close) - half, close, 1000))
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_the_house_index_rows_trade_on_the_days_their_pages_cases_name() -> None:
    """g610 is bought at day 129's open and sold at day 142's, g614 at 137's and 149's; a cross
    inside the first 120 days, or a fall already under way when they end, is no trade; each part
    stands on the one list as its own file gives it."""
    assert INDEX_BLOCKS.items() <= blocks.BLOCKS.items(), "its parts never joined the one list"
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert {"g610", "g614"} <= names, f"pages with no row: {sorted({'g610', 'g614'} - names)}"
    for name, bought, sold in (("g610", 129, 142), ("g614", 137, 149)):
        assert (card_rows.one(name).lines, card_rows.one(name).fill) == (("SPY",), "next_open")
        assert _held(name, 125, 12, 14) == list(range(bought - 1, sold - 1))
        assert _held(name, 100, 12, 14) == []
        assert _held(name, 107, 20, 0) == []
