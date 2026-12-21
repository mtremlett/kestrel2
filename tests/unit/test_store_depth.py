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
    }
    first["1m"] = date(2026, 10, 21)  # two and ten minutes are built back to the one-minute's first
    assert store_depth.owed_back(first, today)["2m"] == (date(2026, 10, 21), date(2026, 12, 14))
