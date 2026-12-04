"""The daily average read from hourly bars (`lab.block_daily`): an hour sees only the days
closed before its own, in both engines, on a hand-worked series and on the golden data."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

from test_lab_fast import _series
from test_strategy import START, _bars

from desk.store import Bar
from lab import blocks, fast

HOURS = 7  #: bars to a session, as a London day's hours


def _hourly(bars: tuple[Bar, ...], sessions: list[int]) -> tuple[Bar, ...]:
    """The bars dated as hours: `sessions[k]` bars to the k-th day, the rest `HOURS` a day."""
    days = [d for d, size in enumerate(sessions) for _ in range(size)]
    days += [len(sessions) + k // HOURS for k in range(len(bars) - len(days))]
    return tuple(replace(b, day=START + timedelta(d)) for b, d in zip(bars, days, strict=False))


def _both(bars: tuple[Bar, ...], n: int) -> tuple[list[bool], list[bool]]:
    """Each bar's firing of `over_daily_ema` at `n` days, by the desk's block and the fast one."""
    block = blocks.BLOCKS["over_daily_ema"].make(n=n)
    desk = [block.see(bar, False) for bar in bars]
    return desk, fast.Shared(bars).fires("over_daily_ema", {"n": n}).tolist()


def test_an_hour_never_reads_its_own_days_close() -> None:
    """Hand-worked at 2 days: sessions closing 12 and 10 seed the average at 11, so the third
    day's 13 fires and its 9 and 10 do not; that day's close of 10 takes it to 10.33 for the
    fourth day's 12. Then on the golden data, hourly, each hour's answer is the same cut at
    that hour (the day's later hours and close unseen) as with the whole series."""
    bars = _hourly(_bars([10, 12, 8, 10, 13, 9, 10, 12]), [2, 2, 3])
    assert _both(bars, 2) == ([k in {4, 7} for k in range(8)],) * 2
    fired = 0
    for label, golden in _series().items():
        hours = _hourly(golden[:300], [])
        desk, quick = _both(hours, 9)
        assert desk == quick, label
        for cut in range(1, len(hours), 5):
            assert _both(hours[:cut], 9) == (desk[:cut], quick[:cut]), (label, cut)
        fired += sum(desk)
    assert fired, "a future-blind test on nothing fired proves nothing"
