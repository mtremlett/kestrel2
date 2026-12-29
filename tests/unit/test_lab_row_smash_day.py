"""g1438's page: a sharp down close inside a rise, bought back the next day."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_smash_day import SMASH_DAY_BLOCKS

Shape = tuple[float, float, float, float, int]  #: open, high, low, close, volume

FUNDS = {"g1438-SPY": "SPY", "g1438-TLT": "TLT", "g1438-GLD": "GLD"}  #: each row and its one fund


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


def test_a_smash_day_is_bought_back_only_on_the_very_next_close_over_its_high() -> None:
    """The page's worked cases on finished bars, and its near misses."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    assert SMASH_DAY_BLOCKS.keys() <= own_parts().keys(), "the one list says no smash-day part"
    rise = _flat([98 + 0.5 * n for n in range(25)], 1)
    smash: Shape = (110, 110.2, 108.2, 108.5, 1000)
    back: Shape = (109, 111, 108.6, 110.8, 1000)
    rest = _flat([111.0] * 8, 1)
    for name, fund in FUNDS.items():
        assert (card_rows.one(name).lines, card_rows.one(name).fill) == ((fund,), "next_open")
        assert _held(name, [*rise, smash, back, *rest]) == [27, 28, 29, 30, 31]
        for spike, bought in [(5, [27]), (6, []), (7, [27])]:
            seen = [*rise, smash, back]
            seen[spike - 1] = _flat([108.6], 1)[0]
            assert _held(name, seen) == bought
        assert _held(name, [*rise, smash, back, *_flat([111, 108.5, 109], 1)]) == [27, 28]
        assert _held(name, [*rise, smash, back, *_flat([111, 108.7, 111], 1)]) == [27, 28, 29, 30]
        assert _held(name, [*rise, (110, 110.2, 108.2, 109.2, 1000), back, *rest]) == []
        falls = _flat([122 - 0.5 * n for n in range(25)], 1)
        assert _held(name, [*falls, smash, back, *rest]) == []
        late: Shape = (109, 110.1, 108.6, 109, 1000)
        assert _held(name, [*rise, smash, late, back, *rest]) == []
