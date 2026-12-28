"""A regression channel's zone (page g2142), as two parts in a file of their own."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab.block_base import Kind
from lab.block_own import own_parts
from lab.block_own_channel import CHANNEL_BLOCKS


def _fires(name: str, kind: Kind, closes: list[int], n: int, wait: int) -> list[int]:
    """The bars, the first being 1, the part fires on with a zone of 20 per cent."""
    part = own_parts()[name]
    assert part.kind is kind
    waits = {"wait": wait} if kind is Kind.ENTRY else {}
    block, fired = part.make(n=n, pct=20, **waits), []
    for at, close in enumerate(closes, 1):
        price = Decimal(close)
        bar = Bar(date(2020, 1, 1) + timedelta(at), price, price, price, price, 1000)
        fired += [at] if block.see(bar, kind is Kind.EXIT) else []
    return fired


def test_the_channel_zone_fires_at_the_levels_its_page_works_out() -> None:
    """The page's levels at five days, and its own settings of 40 days after 150 bars."""
    low, high = "close_in_channel_low_zone", "close_in_channel_high_zone"
    assert (
        {low, high} == CHANNEL_BLOCKS.keys() <= own_parts().keys()
    ), "no part of its own says this signal"
    assert _fires(low, Kind.ENTRY, [100, 100, 100, 101, 101, 100], 5, 5) == [6]
    assert _fires(high, Kind.EXIT, [100, 102, 101, 103, 102, 104], 5, 0) == [6]
    lead = [*range(100, 249)]
    assert _fires(low, Kind.ENTRY, [*lead, 229, 230, 229, 228, 227], 40, 150) == []
    assert _fires(low, Kind.ENTRY, [*lead, 249, 230, 229, 228, 227], 40, 150)[:1] == [151]
