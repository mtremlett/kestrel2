"""g1442's page: a false break under an inside day, bought back over its high."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_false_break import FALSE_BREAK_BLOCKS

Shape = tuple[float, float, float, float, int]  #: open, high, low, close, volume

FUNDS = {"g1442-SPY": "SPY", "g1442-TLT": "TLT", "g1442-GLD": "GLD"}  #: each row and its one fund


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


def test_a_false_break_is_bought_back_over_the_inside_days_high_and_sold_on_its_page_days() -> None:
    """The page's worked cases on finished bars, and its near misses."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    assert FALSE_BREAK_BLOCKS.items() <= blocks.BLOCKS.items(), "its parts never joined the list"
    rise = _flat([98 + 0.5 * n for n in range(25)], 1)
    mother: Shape = (109.5, 111, 109, 110.5, 1000)
    inside: Shape = (110, 110.8, 109.4, 110.2, 1000)
    under: Shape = (109.8, 110.5, 108.8, 109.5, 1000)
    quiet: Shape = (110, 110.5, 109.9, 110, 1000)
    over: Shape = (110.2, 111.5, 110, 111.2, 1000)
    shape = [*rise, mother, inside, under, quiet]
    rest = _flat([111.0] * 8, 1)
    for name, fund in FUNDS.items():
        assert (card_rows.one(name).lines, card_rows.one(name).fill) == ((fund,), "next_open")
        rule = card_rows.one(name).rule
        assert rule and rule.params["exit"] == {"n": rule.params["entry"]["n"]}
        assert _held(name, [*shape, over, *rest]) == [30, 31, 32, 33, 34, 35]
        for spike, bought in [(7, [31]), (8, []), (9, [31])]:
            seen = [*shape, quiet, over]
            seen[spike - 1] = _flat([109.6], 1)[0]
            assert _held(name, seen) == bought
        assert _held(name, [*shape, quiet, over, *rest])[:1] == [31]
        assert _held(name, [*shape, quiet, quiet, over, *rest]) == []
        assert _held(name, [*shape, over, *_flat([111, 108.7, 111], 1)]) == [30, 31]
        assert _held(name, [*shape, over, *_flat([111, 108.9, 111], 1)]) == [30, 31, 32, 33]
        falls = _flat([122 - 0.5 * n for n in range(25)], 1)
        assert _held(name, [*falls, *shape[25:], over, *rest]) == []
        wide: Shape = (110, 111.2, 109.4, 110.2, 1000)
        assert _held(name, [*rise, mother, wide, under, quiet, over, *rest]) == []
        for third in [(109.8, 110.5, 109.5, 109.8, 1000), (109.8, 110.9, 108.8, 109.5, 1000)]:
            assert _held(name, [*rise, mother, inside, third, quiet, over, *rest]) == []
