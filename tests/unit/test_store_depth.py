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


def test_each_sources_first_day_is_asked_and_a_series_short_of_the_rungs_years_named() -> None:
    """Before any fetch, each source is asked its first day of each series and span: the answers
    kept with the day asked, a source with none named, and a series no source holds back over
    the first rung's whole calendar years named short, never judged on a year or two."""
    from collections.abc import Callable

    from desk import store_depth

    today, asked = date(2026, 12, 27), list[tuple[str, str, str]]()
    firsts = {
        ("ibkr", "DAX", "5m"): date(2024, 1, 2),
        ("yahoo", "DAX", "5m"): date(2026, 10, 28),
        ("ibkr", "VIX", "1d"): date(1990, 1, 2),
        ("ibkr", "ES", "1d"): date(2021, 1, 1),
        ("ibkr", "NQ", "1d"): date(2021, 1, 2),
    }

    def source(name: str) -> Callable[[str, str], date | None]:
        def first(series: str, span: str) -> date | None:
            asked.append((name, series, span))
            return firsts.get((name, series, span))

        return first

    wanted = [("DAX", "5m"), ("VIX", "1d")]
    told = store_depth.asked({"ibkr": source("ibkr"), "yahoo": source("yahoo")}, wanted, today, 5)
    assert sorted(asked) == sorted((s, *w) for s in ("ibkr", "yahoo") for w in wanted)
    assert told.on == today
    assert told.first[("DAX", "5m")] == {"ibkr": date(2024, 1, 2), "yahoo": date(2026, 10, 28)}
    assert told.first[("VIX", "1d")] == {"ibkr": date(1990, 1, 2)}
    assert told.unanswered == [("yahoo", "VIX", "1d")]
    assert told.short == [("DAX", "5m")]
    assert told.reaches == [("VIX", "1d")]
    edge = store_depth.asked({"ibkr": source("ibkr")}, [("ES", "1d"), ("NQ", "1d")], today, 5)
    assert (edge.reaches, edge.short) == ([("ES", "1d")], [("NQ", "1d")])
    none = store_depth.asked({"yahoo": source("yahoo")}, [("VIX", "1d")], today, 5)
    assert (none.short, none.reaches) == ([], [])
