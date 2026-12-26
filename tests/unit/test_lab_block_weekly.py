from datetime import date
from decimal import Decimal

from desk.store import Bar
from lab.block_weekly import closed_weeks


def _bar(day: date, o: str, h: str, low: str, c: str, v: int) -> Bar:
    return Bar(day, Decimal(o), Decimal(h), Decimal(low), Decimal(c), v)


_DAYS = [
    _bar(date(2024, 3, 18), "10", "11", "9", "10.5", 100),
    _bar(date(2024, 3, 19), "10.5", "12", "10", "11", 100),
    _bar(date(2024, 3, 20), "11", "11.5", "10.5", "11.2", 100),
    _bar(date(2024, 3, 21), "11.2", "13", "11", "12.5", 100),
    _bar(date(2024, 3, 22), "12.5", "12.8", "12", "12.6", 100),
    _bar(date(2024, 3, 25), "12.6", "12.9", "12.1", "12.2", 200),
    _bar(date(2024, 3, 26), "12.2", "12.4", "11.5", "11.8", 200),
    _bar(date(2024, 3, 27), "11.8", "12.0", "11.0", "11.4", 200),
    _bar(date(2024, 3, 28), "11.4", "14", "11.3", "13.5", 200),  # Good Friday 29 Mar: no bar
    _bar(date(2024, 4, 2), "13.5", "13.7", "13", "13.2", 300),
    _bar(date(2024, 4, 3), "13.2", "13.4", "12.9", "13.0", 300),
]


def test_weeks_are_made_from_daily_bars_only_once_closed_a_holiday_week_whole() -> None:
    """Two whole weeks by hand; the running week is never read; nothing given ever changes."""
    weeks = closed_weeks(_DAYS)
    assert list(weeks) == [
        _bar(date(2024, 3, 22), "10", "13", "9", "12.6", 500),
        _bar(date(2024, 3, 28), "12.6", "14", "11.0", "13.5", 800),
    ]
    assert list(closed_weeks(_DAYS[:9])) == [weeks[0]]  # Easter week unknown till a later day
    assert list(closed_weeks(_DAYS[:5])) == []  # the first week, with no later day, is open
    for n in range(len(_DAYS) + 1):
        given = list(closed_weeks(_DAYS[:n]))
        assert given == list(weeks[: len(given)])
