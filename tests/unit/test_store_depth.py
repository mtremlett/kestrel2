"""The depth each short span's free source holds, and the days a line is owed back to it."""

from __future__ import annotations

from datetime import date


def test_short_spans_held_only_from_14_dec_are_owed_back_to_their_sources_furthest_day() -> None:
    from desk import store_depth

    today = date(2026, 12, 20)
    first = {
        "1m": date(2026, 12, 14),
        "2m": date(2026, 12, 14),
        "10m": date(2026, 12, 14),
        "15m": date(2026, 10, 21),
    }
    owed = store_depth.owed_back(first, today)
    assert owed == {
        "1m": (date(2026, 11, 20), date(2026, 12, 14)),
        "2m": (date(2026, 10, 21), date(2026, 12, 14)),
        "10m": (date(2026, 10, 21), date(2026, 12, 14)),
        "15m": (date(2020, 10, 1), date(2026, 10, 21)),
    }
    first["1m"] = date(2026, 10, 21)  # two and ten minutes are built back to the one-minute's first
    assert store_depth.owed_back(first, today)["2m"] == (date(2026, 10, 21), date(2026, 12, 14))


def test_five_fifteen_and_thirty_minute_bars_are_owed_back_to_october_2020_from_the_broker() -> (
    None
):
    from desk import store_depth
    from desk.spans import FIVE

    today, deep = date(2026, 12, 20), date(2020, 10, 1)
    first = {
        FIVE: date(2025, 12, 1),
        "15m": date(2026, 10, 21),
        "30m": date(2024, 6, 3),
        "1m": date(2026, 12, 14),
    }
    owed = store_depth.owed_back(first, today)
    assert owed.get(FIVE) == (deep, date(2025, 12, 1))
    assert owed.get("15m") == (deep, date(2026, 10, 21))
    assert owed.get("30m") == (deep, date(2024, 6, 3))
    assert owed.get("1m") == (date(2026, 11, 20), date(2026, 12, 14))  # the free month stands
    assert store_depth.owed_back({FIVE: deep}, today) == {}
