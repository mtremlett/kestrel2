"""g601's page: three lower highs and lows, sold over the day before's high."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_prior_high import PRIOR_HIGH_BLOCKS

Shape = tuple[float, float, float, float, int]  #: open, high, low, close, volume

FUNDS = {"g601-SPY": "SPY", "g601-QQQ": "QQQ", "g601-IWM": "IWM"}  #: each row and its one fund


def _held(name: str, shapes: list[Shape]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    days = [date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5) for n in range(len(shapes))]
    bars = [
        Bar(day, Decimal(str(o)), Decimal(str(h)), Decimal(str(lo)), Decimal(str(c)), v)
        for day, (o, h, lo, c, v) in zip(days, shapes, strict=True)
    ]
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def _flat(closes: list[float], around: float = 0) -> list[Shape]:
    """Bars opened at their closes, the high and low this far from them."""
    return [(c, round(c + around, 4), round(c - around, 4), c, 1000) for c in closes]


def test_the_dip_is_sold_on_the_close_over_the_bar_befores_high() -> None:
    """The page's own worked cases, and its near misses."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    sell = "close_over_prior_high"
    assert own_parts().get(sell) is PRIOR_HIGH_BLOCKS[sell], "the walk finds no part saying it"
    rise = _flat([round(80 + n / 10, 1) for n in range(200)], 0.4)
    dip: list[Shape] = [
        (99.8, 100.1, 99.4, 99.8, 1000),
        (99.6, 99.9, 99.2, 99.6, 1000),
        (99.4, 99.7, 99.0, 99.4, 1000),
    ]
    after: list[Shape] = [(99.6, 99.9, 99.2, 99.6, 1000), (100.1, 100.5, 99.7, 100.1, 1000)]
    high = [dip[0], (99.6, 100.4, 99.2, 99.6, 1000), dip[2]]
    low = [*dip[:2], (99.4, 99.7, 99.25, 99.4, 1000)]
    for name, fund in FUNDS.items():
        assert (card_rows.one(name).lines, card_rows.one(name).fill) == ((fund,), "next_open")
        assert _held(name, [*rise, *dip, *after]) == [203, 204]
        assert _held(name, [*rise, *high, *after]) == []
        assert _held(name, [*rise, *low, *after]) == []
        assert _held(name, _flat([round(120 - n / 10, 1) for n in range(203)], 0.4)) == []
