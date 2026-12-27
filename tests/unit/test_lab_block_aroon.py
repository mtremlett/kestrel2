from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab.block_base import Kind
from lab.blocks import BLOCKS


def _bars(closes: list[int]) -> list[Bar]:
    """Each open the close before, high and low the outer two of open and close (the page's)."""
    out, prev = [], closes[0]
    for n, c in enumerate(closes):
        o, d = Decimal(prev), Decimal(c)
        out.append(Bar(date(2020, 1, 1) + timedelta(n), o, max(o, d), min(o, d), d, 1_000_000))
        prev = c
    return out


def _days(name: str, closes: list[int], holding: bool) -> list[int]:
    block = BLOCKS[name].make(n=25)
    return [n + 1 for n, b in enumerate(_bars(closes)) if block.see(b, holding)]


def test_the_aroon_cross_buys_and_sells_on_the_days_its_page_works_out() -> None:
    assert BLOCKS["aroon_up_cross"].kind is Kind.ENTRY
    assert BLOCKS["aroon_down_cross"].kind is Kind.EXIT
    closes = [100 - i for i in range(30)] + [73 + 2 * i for i in range(39)]
    closes += [146 - 3 * i for i in range(60)]
    assert _days("aroon_up_cross", closes, False) == [39]
    assert _days("aroon_down_cross", closes, True) == [80]
    rising = [100 + i for i in range(60)]
    assert _days("aroon_up_cross", rising, False) == []
    assert _days("aroon_down_cross", rising, True) == []
