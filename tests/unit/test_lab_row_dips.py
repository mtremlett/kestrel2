"""Three researched dip pages as rows: each bought on the first day of its fall and on no other."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_falls import FALL_BLOCKS

Shape = tuple[float, float, float, int]  #: high, low, close, volume
FUNDS = ("SPY", "QQQ", "IWM")
WANTED = {"g735", *(f"g616-{fund}" for fund in FUNDS), *(f"g622-{fund}" for fund in FUNDS)}


def _held(name: str, shapes: list[Shape]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    week = date(2024, 1, 8)
    bars = []
    for n, (h, lo, c, v) in enumerate(shapes):
        high, low, close = (Decimal(str(p)) for p in (h, lo, c))
        bars.append(Bar(week + timedelta(n // 5 * 7 + n % 5), close, high, low, close, v))
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def _flat(closes: list[float]) -> list[Shape]:
    """Bars that never moved from their closes."""
    return [(c, c, c, 1000) for c in closes]


def test_each_dip_row_buys_the_first_day_of_its_fall_as_its_pages_cases_say() -> None:
    """The pages' own worked cases, all signals from bar 121 on."""
    assert all(own_parts()[name] is part for name, part in FALL_BLOCKS.items())
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert names >= WANTED, f"pages with no row: {sorted(WANTED - names)}"

    still: Shape = (100, 100, 100, 1000)
    lead, calm, cheap = [still] * 120, (101, 99, 100, 1000), (100, 96, 96.5, 1000)
    low = (97, 95, 96, 1000)
    week = [calm, (100, 97, 97.5, 1000), (98, 96, 96.5, 1000), (99.5, 97, 99, 1000)]
    assert _held("g735", [*lead, *week]) == [122, 123]
    assert _held("g735", [*lead[:118], cheap, low, (103, 99.5, 99.6, 1000)]) == []
    assert _held("g735", [*lead, calm, calm, calm, cheap, low, (96, 94, 95.5, 1000)]) == [124, 125]
    assert _held("g735", [*lead, calm, (100, 97, 97.8, 3000)]) == []

    turns = [100.0, 101.0] * 60
    for fund in FUNDS:
        assert card_rows.one(f"g616-{fund}").lines == (fund,)
        for closes, days in (
            ([*turns, 100, 101], [121]),
            ([*turns[:119], 100, 100, 100], []),
            ([*turns, 100.4], []),
            ([*turns, 100, 100.6, 101], [121, 122]),
            (turns[:119], []),
            ([*turns, 100, 100.4, 100], [121, 122, 123]),
            ([100.0] * 130, []),
        ):
            assert _held(f"g616-{fund}", _flat(closes)) == days, (fund, closes[118:])
        assert card_rows.one(f"g622-{fund}").lines == (fund,)
        for closes, days in (
            ([*[100.0] * 125, 97, 98, 99.9], [126, 127]),
            ([*[100.0] * 125, 98.9], []),
            ([*[100.0] * 110, *[90.0] * 20], []),
        ):
            assert _held(f"g622-{fund}", _flat(closes)) == days, (fund, closes[109:])
