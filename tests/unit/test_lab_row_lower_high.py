"""g1346's page: after lower highs and lower lows, a close over the last lower high."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_lower_high import LOWER_HIGH_BLOCKS

Shape = tuple[float, float, float, float, int]  #: open, high, low, close, volume

FUNDS = {"g1346-SPY": "SPY", "g1346-TLT": "TLT", "g1346-GLD": "GLD"}  #: each row and its one fund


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


def test_a_close_over_the_last_lower_high_is_bought_once_and_held_twenty_one_sessions() -> None:
    """The page's worked cases on finished bars, and its near misses."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    assert all(own_parts()[name] is spot for name, spot in LOWER_HIGH_BLOCKS.items())
    highs = [110.0] * 20 + [110, 111, 112, 113, 112, 111, 110, 109, 108, 109]
    highs += [110, 111, 110, 109, 108, 107, 108, 109, 110, 110, 111, 112]
    lead = _flat([high - 1 for high in highs], 1)
    rest = _flat([112.0] * 30, 1)
    for name, fund in FUNDS.items():
        assert (card_rows.one(name).lines, card_rows.one(name).fill) == ((fund,), "next_open")
        rule = card_rows.one(name).rule
        assert rule and (rule.stop, rule.params["stop"]) == ("stop_from_paid", {"n": 20, "k": 6})
        assert _held(name, [*lead, *rest]) == [*range(43, 64)]
        early = [*lead[:38], *_flat([112.0], 1), *lead[39:]]
        assert _held(name, [*early, *rest[:4]]) == []
        even = [*lead[:27], *_flat([107.0, 105, 107], 1), *lead[30:]]
        assert _held(name, [*even, *rest]) == []
        rise = [*lead[:30], *_flat([112.0, 113, 112], 1), *lead[33:]]
        assert _held(name, [*rise, *_flat([115.0] * 5, 1)]) == []
        assert _held(name, [*lead, *rest[:2], *_flat([99.9, *[112.0] * 9], 1)]) == [43, 44]
        assert _held(name, [*lead, *rest[:2], *_flat([100.1, *[112.0] * 3], 1)]) == [*range(43, 49)]
