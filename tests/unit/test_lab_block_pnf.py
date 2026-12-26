from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab.block_base import Kind
from lab.blocks import BLOCKS


def _fired(closes: list[int]) -> list[int]:
    spot = BLOCKS["pnf_double_top"]
    assert spot.kind is Kind.ENTRY
    assert set(spot.params) == {"box", "reversal"}
    block = spot.make(box=Decimal(1), reversal=3)
    out = []
    for n, c in enumerate(closes):
        d = Decimal(c)
        if block.see(Bar(date(2024, 1, 1) + timedelta(n), d, d, d, d, 1000), False):
            out.append(c)
    return out


def test_a_double_top_breakout_fires_on_the_close_that_tops_the_last_rising_column_and_never_without_a_reversal() -> None:  # noqa: E501  # fmt: skip
    assert _fired([10, 11, 12, 13, 14, 15, 14, 13, 12, 13, 14, 15, 16, 17]) == [16]
    assert _fired([10, 11, 12, 13, 14, 15, 14, 13, 14, 15, 16]) == []
    assert _fired([10, 11, 12, 13, 14, 15, 14, 13, 12, 17, 18]) == [17]
    assert _fired([10, 11, 12, 13, 14, 15, 14, 13, 12, 13, 14, 15]) == []
