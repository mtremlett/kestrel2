from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab.block_base import Kind
from lab.blocks import BLOCKS


def _bars(name: str, closes: list[Decimal], holding: bool) -> list[int]:
    block = BLOCKS[name].make(n=20, level=Decimal(100))
    out = []
    for n, c in enumerate(closes):
        if block.see(Bar(date(2020, 1, 1) + timedelta(n), c, c, c, c, 1_000_000), holding):
            out.append(n + 1)
    return out


def test_the_cci_buys_and_sells_on_the_bars_its_page_works_out() -> None:
    assert BLOCKS["cci_falls_under"].kind is Kind.ENTRY
    assert BLOCKS["cci_over"].kind is Kind.EXIT
    first = [Decimal(100)] * 125 + [Decimal(97), Decimal(97), Decimal(104)]
    assert _bars("cci_falls_under", first, False) == [126]
    assert _bars("cci_over", first, True) == [128]
    swing = [Decimal(100 + 2 * (i % 2)) for i in range(125)]
    assert _bars("cci_falls_under", [*swing, Decimal("99.6")], False) == []
    assert _bars("cci_falls_under", [*swing, Decimal(99)], False) == [126]
    late = [Decimal(100)] * 115 + [Decimal(97)] * 25
    assert _bars("cci_falls_under", late, False) == [116]


def test_the_cci_measures_each_day_against_its_own_average_not_todays() -> None:
    # the textbook form (every day against today's average) also fires on bar 25: this must not
    steps = "0 -2 -2 -2 -2 2 2 0 2 2 0 0 2 2 2 -2 -2 0 -2 2 -2 -2 2 0 -2 2 2 -2 0 2 -2 0 2 -2 2 -2"
    steps += " 2 -2 0 2 2 0 0 2 -2 0 0 -2 0 0 -2 0 -2 2 0 0 2 -2 -2 -2"
    closes = [Decimal(100 + int(s)) for s in steps.split()]
    assert len(closes) == 60
    assert _bars("cci_falls_under", closes, False) == [45, 48, 51, 58]
