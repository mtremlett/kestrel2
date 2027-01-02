"""g1353's page: a close three average ranges over an 80-day average that adapts."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import blocks, card_rows
from lab.block_own_fractal import FRACTAL_BLOCKS

Shape = tuple[float, float, float, float, int]  #: open, high, low, close, volume

FUNDS = {"g1353": "DBC"}  #: each row and its one fund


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


def test_the_fractal_band_is_bought_over_its_upper_line_and_sold_under_its_lower_one() -> None:
    """The page's worked cases on finished bars, and its near misses."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    assert FRACTAL_BLOCKS.items() <= blocks.BLOCKS.items(), "its parts never joined the list"
    flat: list[Shape] = [(100, 101, 99, 100, 1000)] * 80
    jump: Shape = (100, 110, 99, 109, 1000)
    calm: Shape = (109, 109.5, 108, 109, 1000)
    for name, fund in FUNDS.items():
        assert (card_rows.one(name).lines, card_rows.one(name).fill) == ((fund,), "next_open")
        rule = card_rows.one(name).rule
        assert rule and (rule.stop, rule.params["stop"]) == ("stop_from_paid", {"n": 20, "k": 6})
        assert _held(name, [*flat, jump, calm, (108, 108, 96, 97, 1000), calm]) == [81, 82]
        assert _held(name, [*flat, jump, calm, (108, 108, 96, 99.8, 1000)]) == [81, 82, 83]
        assert _held(name, [*flat, (100, 110, 99, 107.9, 1000)]) == [81]
        assert _held(name, [*flat, (100, 110, 99, 107.7, 1000)]) == []
        assert _held(name, [*flat[1:], jump, calm]) == []
