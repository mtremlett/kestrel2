"""g2013's and g2012's pages: the Dow's seventh up day, the Nasdaq's fifth up week."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_up_run import UP_RUN_BLOCKS

Shape = tuple[float, float, float, float, int]  #: open, high, low, close, volume

FUNDS = {"g2013": "DIA", "g2012": "QQQ"}  #: each row and its one fund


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


def test_the_seventh_up_day_and_the_fifth_up_week_are_bought_once_and_held_their_time() -> None:
    """The page's worked cases on finished bars, and its near misses."""
    assert UP_RUN_BLOCKS.items() <= blocks.BLOCKS.items(), "its part never joined the one list"
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    for name, fund in FUNDS.items():
        assert (card_rows.one(name).lines, card_rows.one(name).fill) == ((fund,), "same_close")
    run = [*[100.0] * 200, 99, *range(100, 108), 106, *range(107, 114), 112, 111, 110]
    assert _held("g2013", _flat([*run, *range(111, 118), *[117.0] * 5])) == [*range(208, 227)]
    assert _held("g2013", _flat([*[120.0] * 200, *run[200:]])) == []
    assert _held("g2013", _flat([*run[9:209], *[107.0] * 9])) == []
    assert _held("g2013", _flat([*[100.0] * 208, *range(101, 107), *[106.0] * 5])) == []
    weeks = [100, 99, 100, 101, 102, 103, 104, 105, 104, 105, 106, 107, 108, 109]
    ends = {"plain": [108, 107, 106, 106], "eighth": [110, 111, 112, 113]}
    for end in ends.values():
        days = [float(week) for week in [*weeks, *end] for _ in range(5)]
        assert _held("g2012", _flat(days)) == [*range(35, 85)]
    for short in [[100, 99, 100, 101, 101, 102, 103, 104], [99, 100, 101, 102, 103, 104]]:
        assert _held("g2012", _flat([float(week) for week in short for _ in range(5)])) == []
