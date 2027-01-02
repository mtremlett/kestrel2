"""Kestner's parts: bought as the 10 less 50 day oscillator rises in a market with no trend, sold
as it falls."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab.block_own_kestner import KESTNER_BLOCKS


def _held(closes: list[int], still: bool = False) -> list[int]:
    """The days, the first being 1, after whose closes the parts are in at 10, 50, 14 and 30: each
    day's range is a point either side of its close or, `still`, the same wide one every day, which
    has no direction."""
    entry, leave = (spot.make for spot in KESTNER_BLOCKS.values())
    buy, sell = entry(fast=10, slow=50, days=14, level=30), leave(fast=10, slow=50)
    held, days = False, []
    for n, whole in enumerate(closes, 1):
        close = Decimal(whole)
        high, low = (Decimal(500), Decimal(10)) if still else (close + 1, close - 1)
        bar = Bar(date(2018, 1, 1) + timedelta(n), close, high, low, close, 1000)
        rises, falls = buy.see(bar, held), sell.see(bar, held)
        held = not falls if held else rises
        days += [n] if held else []
    return days


def test_the_parts_buy_an_untrended_rise_and_sell_a_fall() -> None:
    """Level closes, then ones a point higher: the short average climbs for ten days and then
    stands still while the long one climbs on."""
    parts = ["kestner_oscillator_rises_untrended", "kestner_oscillator_falls"]
    assert list(KESTNER_BLOCKS) == parts
    level, higher = [100], [101]
    held = _held([*level * 55, *higher * 20])
    assert held == list(range(56, 66)), "in at the first rise, out at the first fall"
    assert _held([*level * 50, *higher]) == [51], "fifty-one closes are enough"
    assert _held([*level * 49, *higher]) == [], "fifty are not"
    climb = [*range(100, 160), 162]  #: a point a day, the oscillator level, then two at once
    assert _held(climb) == [], "no buy while the trend index is at 100"
    assert _held(climb, still=True) == [61], "the same closes with no direction are bought"
    assert _held(level * 90) == [], "an oscillator that stands still buys nothing"
