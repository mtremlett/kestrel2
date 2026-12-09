"""The VWAP blocks, known answers worked by hand: the close more than its distance under, or
back at or over, the volume-weighted average of the bars since the anchor (the session, the
week, the last swing high or low), the desk's blocks and the fast engine alike, and neither
reading a bar after the one it judges."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

import pytest
from test_strategy import _walk

from desk.store import Bar
from lab import blocks, fast, fast_vwap, grid

MONDAY = date(2026, 11, 30)


def _bar(day: int, high: str, low: str, close: str, volume: int) -> Bar:
    at, c = MONDAY + timedelta(day), Decimal(close)
    return Bar(at, c, Decimal(high), Decimal(low), c, volume)


def _flat(day: int, price: str, volume: int) -> Bar:
    """A bar whose high, low and close are one price: its typical price."""
    return _bar(day, price, price, price, volume)


def _both(name: str, bars: list[Bar], **params: int | Decimal) -> list[bool]:
    """What the desk's block and the fast engine fire on each bar, held to be the same."""
    block = blocks.BLOCKS[name].make(**params)
    slow = [block.see(bar, False) for bar in bars]
    assert fast.Shared(bars).fires(name, params).tolist() == slow, name
    return slow


#: Swing anchors, n = 3: the low 8 (bar 1) anchors bars 2 and 3, then leaves the window and
#: 8.6 (bar 3) anchors bar 4; the high 10 anchors bar 2, then 9 (bar 2) bars 3 and 4.
SWING = [_flat(0, "10", 100), _flat(1, "8", 100), _flat(2, "9", 300), _flat(3, "8.6", 100)]
SWING += [_flat(4, "8.7", 100)]


def test_vwap_and_avwap_anchor_known_answers() -> None:
    # the session: typical prices 29/3 (9 is under), 31/3, 10 (a tie is not under), no volume;
    # then two bars of one day, 10 and 9 at 100 each (9 under 9.5); the next day starts afresh
    day = [_bar(0, "12", "8", "9", 1), _bar(1, "12", "8", "11", 1), _bar(2, "12", "8", "10", 1)]
    day += [_bar(3, "12", "8", "8", 0), _flat(4, "10", 100), _flat(4, "9", 100), _flat(5, "9", 1)]
    assert _both("under_vwap", day, pct=0) == [True, False, False, False, False, True, False]
    # the week: 10, 11, (1000 + 1200 + 1800) / 400 = 10, still 10 on no volume; Monday 9 alone;
    # a Monday of no volume has no average: neither side fires
    week = [_flat(0, "10", 100), _flat(1, "12", 100), _flat(2, "9", 200), _flat(3, "10", 0)]
    week += [_flat(4, "9.9", 0), _flat(7, "9", 100), _flat(8, "8", 300)]  # 3300 / 400 = 8.25
    week += [_flat(14, "9", 0)]
    assert _both("under_avwap_week", week, pct=0) == [0, 0, 1, 0, 1, 0, 1, 0]
    # 1% under: 9.9 is exactly 1% under 10 (not more), 8 is 3% under 8.25
    assert _both("under_avwap_week", week, pct=1) == [0, 0, 1, 0, 0, 0, 1, 0]
    assert _both("back_over_avwap_week", week) == [1, 1, 0, 1, 0, 1, 0, 0]
    # 3500 / 400 = 8.75 over 9, 4360 / 500 = 8.72 under 8.6, 1730 / 200 = 8.65 over 8.7
    assert _both("under_avwap_low", SWING, n=3, pct=0) == [False, False, False, True, False]
    # 8.6 is 1.38% under 8.72: more than 1.3%, not 1.4%
    assert _both("under_avwap_low", SWING, n=3, pct=Decimal("1.3")) == [0, 0, 0, 1, 0]
    assert not any(_both("under_avwap_low", SWING, n=3, pct=Decimal("1.4")))
    assert _both("back_over_avwap_low", SWING, n=3) == [False, False, True, False, True]
    # 4500 / 500 = 9 a tie, 3560 / 400 = 8.9 under 8.6, 4430 / 500 = 8.86 under 8.7
    assert _both("under_avwap_high", SWING, n=3, pct=0) == [False, False, False, True, True]
    assert _both("back_over_avwap_high", SWING, n=3) == [False, False, True, False, False]
    # a price past 2**53 steps (rounded as a float), or a price times volume past the desk's 28
    # digits (rounded as a decimal): the fast engine refuses, never guesses
    price = [_bar(0, "90.07199254741001", "90.0719925474099", "90.07199254740995", 1)]
    sums = [_flat(0, "9007199254740.991", 1), _flat(0, "9007199254740.990", 4 * 10**15)]
    for long in (price, sums):
        with pytest.raises(grid.TooClose, match="too long"):
            fast.Shared(long).fires("under_vwap", {"pct": 0})


def test_an_anchor_never_reads_a_bar_after_the_one_judged() -> None:
    walk = [
        replace(b, volume=1000 + 900 * (k * 7 % 5 - 2) // 2) for k, b in enumerate(_walk(3, 400))
    ]
    for name, params in (
        (each, ({"n": n} if n else {}) | ({"pct": Decimal("0.2")} if "under" in each else {}))
        for each in fast_vwap.VWAP_FIRES
        for n in ((2, 20) if each.endswith(("low", "high")) else (0,))
    ):
        whole = _both(name, walk, **params)
        assert 50 < sum(whole) < 350, name  # it fires, and not always
        for cut in (1, 2, 19, 20, 21, 199):
            assert fast.Shared(walk[:cut]).fires(name, params).tolist() == whole[:cut], name
