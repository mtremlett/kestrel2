"""g2155's page: a failed new high, then a failed new low, in a rise."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_two_failures import TWO_FAILURES_BLOCKS

Day = tuple[float, float, float]  #: high, low, close


def _held(name: str, days: list[Day]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    bars = []
    for n, day in enumerate(days):
        high, low, close = (Decimal(str(round(price, 4))) for price in day)
        on = date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5)
        bars.append(Bar(on, close, high, low, close, 1000))
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def _line(first: float, step: float) -> list[Day]:
    """Two hundred days of closes in a line, the high and low 0.3 from them."""
    closes = [first + step * n for n in range(200)]
    return [(c + 0.3, c - 0.3, c) for c in closes]


def test_a_failed_new_high_then_a_failed_new_low_in_a_rise_is_bought_for_four_days() -> None:
    """The page's worked cases, and each part of the rule missed by one step."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert "g2155" in names, "page with no row: g2155"
    row = card_rows.one("g2155")
    assert (row.lines, row.fill) == (("SPY",), "same_close")
    assert TWO_FAILURES_BLOCKS.items() <= blocks.BLOCKS.items(), "its part never joined the list"
    rise = _line(100, 0.1)
    before: list[Day] = [(119.4, 118.8, 119.0), (118.6, 117.8, 118.0)]
    bull, bear = (118.9, 117.3, 117.5), (118.0, 116.9, 117.8)
    after: list[Day] = [
        (118.2, 117.5, 118.0),
        (118.5, 117.2, 117.6),
        (118.1, 117.0, 117.9),  #: the pattern again while held
        (118.3, 117.4, 117.7),
        (118.3, 117.4, 117.7),
    ]
    assert _held("g2155", [*rise, *before, bull, bear, *after]) == [204, 205, 206, 207]
    on_sale: list[Day] = [
        (118.2, 117.5, 118.0),
        (118.3, 117.4, 118.1),
        (118.6, 117.2, 117.5),
        (118.0, 116.9, 117.8),  #: the pattern again on the day of the sale
        (118.1, 117.0, 117.7),
    ]
    assert _held("g2155", [*rise, *before, bull, bear, *on_sale]) == [204, 205, 206, 207]
    misses: list[tuple[Day, Day]] = [
        ((118.6, 117.3, 117.5), bear),  #: the high only level with the day before
        ((118.9, 117.3, 118.0), (118.6, 116.9, 118.2)),  #: the first close only level
        (bull, (118.0, 117.3, 117.8)),  #: the low only level
        (bull, (118.0, 116.9, 117.5)),  #: the second close only level
    ]
    for first, second in misses:
        assert _held("g2155", [*rise, *before, first, second]) == []
    fall = _line(200, -0.4)
    low: list[Day] = [(120.3, 119.7, 120.0), (119.6, 118.8, 119.0)]
    under: list[Day] = [*low, (119.9, 118.3, 118.5), (119.0, 117.9, 118.8)]
    assert _held("g2155", [*fall, *under]) == []  #: under the 200-day average
    high: list[Day] = [(125.4, 124.8, 125.0), (124.6, 123.8, 124.0)]
    over: list[Day] = [*high, (124.9, 123.3, 123.5), (124.0, 122.9, 123.8)]
    assert _held("g2155", [*rise, *over]) == []  #: over the 10-day average
    flat: list[Day] = [(c + 0.3, c - 0.3, c) for c in (113.0, 121.0, *[117.5] * 5)]
    #: under its mean of ten closes, not of nine or eleven
    ten = [*rise, *flat, *before, bull, bear]
    assert _held("g2155", ten) == [211]
    for lead, bought in [(195, []), (196, [200])]:  #: 200 closes are needed
        assert _held("g2155", [*rise[200 - lead :], *before, bull, bear]) == bought
