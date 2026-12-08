"""The roll-up: coarser bars built from 1m bars, hand-worked, aligned to the session open."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest

import desk.rollup
from desk import venues
from desk.rollup import Candle, merged, monthly, rollup, weekly

OPEN = datetime(2026, 11, 16, 8, 0, tzinfo=UTC)  # a London Monday in winter: 08:00 to 16:30


def minute(n: int, price: int | None = None) -> Candle:
    """The 1m bar n minutes after the open: open n, high n+2, low n-1, close n+1, volume 10."""
    p = Decimal(n if price is None else price)
    return Candle(OPEN + timedelta(minutes=n), p, p + 2, p - 1, p + 1, 10, "ibkr")


def test_five_minute_bars_are_worked_by_hand() -> None:
    got = rollup("LSE", [minute(n) for n in range(10)], "5m")
    assert [(c.start, c.open, c.high, c.low, c.close, c.volume, c.source) for c in got] == [
        (OPEN, Decimal(0), Decimal(6), Decimal(-1), Decimal(5), 50, "rollup:1m"),
        (
            OPEN + timedelta(minutes=5),
            Decimal(5),
            Decimal(11),
            Decimal(4),
            Decimal(10),
            50,
            "rollup:1m",
        ),
    ]


def test_a_gap_or_a_partial_interval_is_not_written() -> None:
    held = [minute(n) for n in range(13) if n != 3]  # 08:03 missing; 08:10-08:12 part-built
    assert [c.start for c in rollup("LSE", held, "5m")] == [OPEN + timedelta(minutes=5)]


def test_no_bar_crosses_the_session_break() -> None:
    day = [minute(n) for n in range(510)]  # the whole 8h30 session
    assert [c.start for c in rollup("LSE", day, "4h")] == [OPEN, OPEN + timedelta(hours=4)]
    two = rollup("LSE", day, "2h")  # four whole 2h bars; 16:00-18:00 would pass the close
    assert [c.start for c in two] == [OPEN + timedelta(hours=2 * n) for n in range(4)]
    assert two[0].volume == 120 * minute(0).volume
    last = rollup("LSE", day, "1h")[-1]  # 16:00-17:00 would pass the 16:30 close
    assert last.start == OPEN + timedelta(hours=7)
    assert len(rollup("LSE", day, "30m")) == 17
    assert rollup("LSE", [minute(-5), minute(600)], "5m") == []  # before the open, after the close


def test_a_base_timeframe_the_store_does_not_know_is_refused_never_read_as_one_minute_bars() -> (
    None
):
    for base, timeframe in (("1d", "5m"), ("30s", "5m"), ("5min", "15m"), ("1m", "3m")):
        with pytest.raises(ValueError, match=f"{timeframe} bars cannot be built from {base}"):
            rollup("LSE", [minute(n) for n in range(10)], timeframe, base)


def test_two_hour_bars_roll_from_the_hour_inside_the_session() -> None:
    hours = [minute(60 * h, 100 + h) for h in range(10)]  # one bar an hour, 1h bars
    two = rollup("LSE", hours, "2h", base="1h")  # 08:00 to 17:00 held, the close 16:30
    assert [c.start for c in two] == [OPEN + timedelta(hours=2 * n) for n in range(4)]
    assert (two[0].open, two[0].high, two[0].low, two[0].close, two[0].volume) == (
        Decimal(100),
        Decimal(103),
        Decimal(99),
        Decimal(102),
        20,
    )
    assert {c.source for c in two} == {"rollup:1h"}  # 16:00-18:00, held whole, passes the close


def day(d: int, price: int) -> Candle:
    """The daily bar of November d 2026: open price, high price+5, low price-3, close price+1."""
    p = Decimal(price)
    return Candle(datetime(2026, 11, d, tzinfo=UTC), p, p + 5, p - 3, p + 1, 100, "stooq")


def test_weekly_bars_need_every_session_of_the_week() -> None:
    week = [day(16 + i, 10 * (i + 1)) for i in range(5)]
    got = weekly("LSE", week + [day(23, 7), day(24, 7)])  # the second week is only part-held
    assert [(c.start, c.open, c.high, c.low, c.close, c.volume, c.source) for c in got] == [
        (
            datetime(2026, 11, 16, tzinfo=UTC),
            Decimal(10),
            Decimal(55),
            Decimal(7),
            Decimal(51),
            500,
            "rollup:1d",
        )
    ]
    assert weekly("LSE", week[:3] + week[4:]) == []  # Thursday missing


@pytest.mark.parametrize(
    ("venue", "year", "month", "last"),
    [("LSE", 2026, 8, 28), ("US", 2026, 11, 30), ("LSE", 2026, 11, 30)],
)
def test_a_monthly_bar_closes_on_the_calendars_last_session(
    venue: str, year: int, month: int, last: int
) -> None:
    """LSE shuts Monday 31 August (bank holiday), so August closes on Friday the 28th."""
    first = datetime(year, month, 1, tzinfo=UTC).date()
    held = venues.sessions(venue, first, (first + timedelta(31)).replace(day=1) - timedelta(1))
    assert held[-1].day == last
    days = [
        Candle(datetime(d.year, d.month, d.day, tzinfo=UTC), Decimal(i + 10), Decimal(i + 20),
               Decimal(i + 5), Decimal(i + 11), 100, "stooq")
        for i, d in enumerate(held)
    ]  # fmt: skip
    (bar,) = monthly(venue, days)
    assert (bar.start, bar.open, bar.close, bar.volume) == (
        datetime(year, month, 1, tzinfo=UTC), Decimal(10), Decimal(len(held) + 10), 100 * len(held),
    )  # fmt: skip
    assert (bar.high, bar.low) == (Decimal(len(held) + 19), Decimal(5))
    assert monthly(venue, days[:-1]) == []  # the last session missing: no bar


def test_a_pulled_bar_wins_over_a_rolled_one_and_a_disagreement_is_a_fault() -> None:
    built = rollup("LSE", [minute(n) for n in range(15)], "5m")  # 08:00, 08:05, 08:10
    same = replace(built[0], source="ibkr")
    off = Candle(built[1].start, Decimal(5), Decimal(12), Decimal(4), Decimal(10), 50, "yf")
    kept, faults = merged([same, off], built)
    assert [(c.start, c.source) for c in kept] == [
        (OPEN, "ibkr"),
        (OPEN + timedelta(minutes=5), "yf"),
        (OPEN + timedelta(minutes=10), "rollup:1m"),
    ]
    assert faults == [(off, built[1])]  # the agreeing pulled bar is no fault


def test_a_rolled_hour_equals_its_twelve_five_minute_bars() -> None:
    fives = rollup("LSE", [minute(n) for n in range(60)], "5m")
    (hour,) = rollup("LSE", fives, "1h", base="5m")
    assert (hour.start, hour.open, hour.high, hour.low, hour.close, hour.volume) == (
        OPEN,
        fives[0].open,
        max(c.high for c in fives),
        min(c.low for c in fives),
        fives[-1].close,
        sum(c.volume for c in fives),
    )
    assert len(fives) == 12 and hour.source == "rollup:5m"


def test_the_calendar_is_asked_once_per_day_not_once_per_candle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[str] = []
    sessions, hours = venues.sessions, venues.hours

    def counted(name: str, real: Callable[..., Any]) -> Callable[..., Any]:
        def ask(*args: Any) -> Any:
            asked.append(name)
            return real(*args)

        return ask

    # Only the roll-up's own questions are counted: the calendar asks itself more on a cold
    # cache (hours reads sessions), so patching venues' own names counted 2 or 5 by test order.
    calendar = SimpleNamespace(sessions=counted("s", sessions), hours=counted("h", hours))
    monkeypatch.setattr(desk.rollup, "venues", calendar)
    venues.hours.cache_clear()
    got = rollup("LSE", [minute(n) for n in range(510)], "5m")
    assert len(got) == 102 and got[0].open == Decimal(0) and got[-1].close == Decimal(510)
    assert len(asked) <= 2
