"""g2068's page: a strong day on more volume, four to ten days off a low."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own_follow_through import FOLLOW_THROUGH_BLOCKS

Shape = tuple[float, float, float, float, int]  #: open, high, low, close, volume

FUNDS = {"g2068": "SPY"}  #: each row and its one fund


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


def test_a_follow_through_day_is_bought_on_days_four_to_ten_and_sold_under_the_low() -> None:
    """The page's worked cases on finished bars, and its near misses."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    calm = [100.0] * 130
    strong: Shape = (91, 92, 90.6, 91.8, 1500)
    rally = [90, 90.5, 90.6, 90.7]
    for name, fund in FUNDS.items():
        assert (card_rows.one(name).lines, card_rows.one(name).fill) == ((fund,), "next_open")
        rule = card_rows.one(name).rule
        assert rule and rule.params["exit"] == {"n": rule.params["entry"]["n"]}
        assert {rule.entry, rule.exit} == FOLLOW_THROUGH_BLOCKS.keys()
        ready = _flat([*calm, *rally])
        assert _held(name, [*ready, strong, *_flat([91.8] * 80)]) == [*range(135, 195)]
        assert _held(name, [*ready, strong, *_flat([91.8, 89.9, 90, 90.1])]) == [135, 136]
        assert _held(name, [*ready, strong, *_flat([91.8, 90, 90.1])]) == [135, 136, 137, 138]
        assert _held(name, [*ready, (91, 92, 90.6, 91.8, 1000), *_flat([91.8] * 9)]) == []
        assert _held(name, [*ready, (91, 92, 90.6, 91.6, 1500), *_flat([91.6] * 9)]) == []
        assert _held(name, [*_flat([*calm, *rally[:3]]), strong, *_flat([91.8] * 9)]) == []
        tenth = _flat([*calm, *rally, *[90.7] * 6])
        assert _held(name, [*tenth, strong]) == [141]
        assert _held(name, [*tenth, *_flat([90.7]), strong, *_flat([91.8] * 9)]) == []
        assert _held(name, [*_flat([*calm, 93, 93.5, 93.6, 93.7]), (94, 95, 93, 95, 1500)]) == []
        for lead, bought in [(125, []), (124, [134])]:
            years = _flat([*[100.0] * 5, *[97.5] * lead, *rally])
            assert _held(name, [*years, strong]) == bought
