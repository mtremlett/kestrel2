"""The daily average a sub-daily row filters on (`lab.block_daily`): an hour reads the days closed
before its own and never its own day's close (B3), by both engines, which agree."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

from test_lab_fast import _series

from desk.store import Bar
from lab import blocks, fast
from lab.fast_bands import Params

HOURS = 7  #: bars a session, as the store's 1h span gives a London day


def _hours(closes: list[int] | tuple[Bar, ...], per: int = HOURS) -> tuple[Bar, ...]:
    """Bars `per` to a day: whole closes as flat bars, or a golden series' bars re-dated."""
    first = date(2024, 1, 1)
    bars = [Bar(first, *(Decimal(c),) * 4, 1000) if isinstance(c, int) else c for c in closes]
    return tuple(replace(b, day=first + timedelta(k // per)) for k, b in enumerate(bars))


def _both(bars: tuple[Bar, ...], params: Params) -> tuple[list[bool], list[bool]]:
    """Each bar's firing by the desk's block and by the fast engine."""
    block = blocks.BLOCKS["over_daily_ema"].make(**params)
    desk = [block.see(bar, False) for bar in bars]
    return desk, fast.Shared(bars).fires("over_daily_ema", params).tolist()


def test_an_hour_never_reads_its_own_days_close() -> None:
    #: Two hours a day, EMA2: days close 10, 12 (seed 11), 13 (11 + 2/3 x 2 = 12.33). Day 3's
    #: 10 is under 11, its 13 is; day 4's 12 is under 12.33, its 13 over: the 6th and 8th.
    known = _both(_hours([10, 10, 10, 12, 10, 13, 12, 13], per=2), {"n": 2})
    assert known == ([False] * 5 + [True, False, True],) * 2
    for bars in (_hours(b) for b in _series().values()):
        full = _both(bars, {"n": 9})
        ends = [k for k in range(1, len(bars)) if bars[k].day != bars[k - 1].day]
        for end in ends[::5]:  #: every fifth day, its close (the last hour) taken away
            cut = _both(bars[: end - 1], {"n": 9})
            assert cut == (full[0][: end - 1], full[1][: end - 1]), (bars[end - 1].day, end)
        assert full[0] == full[1] and any(full[0])


def test_on_daily_bars_it_reads_the_average_to_the_bar_before() -> None:
    for label, bars in _series().items():
        for n in (9, 21, 50):
            desk, quick = _both(bars, {"n": n})
            assert desk == quick and any(desk), (label, n)
