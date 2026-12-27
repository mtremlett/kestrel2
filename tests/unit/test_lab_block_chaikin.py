from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab.block_base import Kind
from lab.blocks import BLOCKS

_D = Decimal


def _fired(days: list[tuple[Decimal, Decimal, Decimal]]) -> list[int]:
    spot = BLOCKS["chaikin_money_flow_over"]
    assert spot.kind is Kind.ENTRY
    block = spot.make(n=20, level=_D("0.10"))
    out = []
    for n, (high, low, close) in enumerate(days):
        bar = Bar(date(2020, 1, 1) + timedelta(n), close, high, low, close, 1_000_000)
        if block.see(bar, False):
            out.append(n + 1)
    return out


def test_the_money_flow_clears_its_level_on_the_days_its_page_works_out() -> None:
    flat = [(_D(101), _D(99), _D(100))] * 130
    first = flat + [(101 + _D(i), _D("99.5") + i, _D("100.9") + i) for i in range(1, 11)]
    assert _fired(first)[0] == 133
    low = flat + [(102 + _D(i), _D("99.5") + i, _D("100.2") + i) for i in range(1, 11)]
    assert _fired(low) == []
    fourth = [(_D(201), _D(199), _D(200))] * 100 + [(_D(101), _D(99), _D("100.9"))] * 30
    assert 130 in _fired(fourth), "money flow 0.90 on day 130: the block reads no average"
    fifth = [(c + _D("0.1"), c - _D("1.1"), c) for c in (_D(100 + i) for i in range(140))]
    fifth[109] = (_D(209), _D(209), _D(209))
    got = _fired(fifth)
    assert not [d for d in got if 110 <= d <= 129] and 130 in got and 109 in got
