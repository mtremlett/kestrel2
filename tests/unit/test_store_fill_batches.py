"""The store fill's batches: a venue's twin symbols apart, and a batch's size and order."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from test_store_fill import DAY_TIME, NIGHT, OLD, Rig, line

from desk import backfill, bars, store_fill
from desk.store import Refused


def test_the_same_symbol_on_both_venues_is_never_in_one_batch_and_each_line_has_its_own_unit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(store_fill, "firsts", lambda _home: {})  # held depth: its own test
    rig = Rig(tmp_path)
    uk, us = line("BA", "LSE"), line("BA", "US")
    rig.lines, rig.units = {("LSE", "BA"): uk, ("US", "BA"): us}, {"lse": 100, "us": 1}
    rig.tiers = [{("US", "BA")}]
    for ln in (uk, us):
        rig.put(rig.hot, "30m", ln, OLD)
        rig.put(rig.long, "30m", ln, OLD)
        rig.put(rig.long, "daily", ln, NIGHT.date(), 1 if ln is uk else 100)
    rig.run()
    assert rig.asked == [("BA", "30m")] and rig.reads == [("us", ["BA"])]
    rig.run(NIGHT + timedelta(minutes=1))
    assert rig.asked == [("BA", "30m")] and rig.reads == [("lse", ["BA"])]
    day = datetime(2026, 11, 25, tzinfo=UTC)
    got = {ln.venue: bars.timed(rig.hot, ln, "30m", day, day + timedelta(1)) for ln in (uk, us)}
    assert got["US"][0].close == Decimal(100) and got["LSE"][0].close == Decimal(1)


def test_a_batch_is_as_many_pages_as_its_time_holds_and_a_small_one_far_fewer(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    many = [line(f"T{n:03}") for n in range(70)]
    rig.lines, rig.tiers, rig.pages = {(x.venue, x.symbol): x for x in many}, [set()], 20
    for ln in many:
        rig.put(rig.long, "30m", ln, OLD)
        rig.put(rig.long, "daily", ln, NIGHT.date())
    rig.answer = lambda _: ()
    rig.run()
    assert len(rig.asked) == 1200 and len({s for s, _ in rig.asked}) == 60 and rig.opens == [45]
    rig.run(DAY_TIME)
    assert (
        len({s for s, _ in rig.asked}) == 1 and rig.opens[-1] == 5
    )  # a first line over the size goes alone
    rig.pages = 5
    rig.run(DAY_TIME)
    assert len(rig.asked) == 30 and rig.opens[-1] == 5  # 33 pages fit six lines of five, not seven


def test_every_newest_bar_ask_goes_out_before_any_older_history_ask(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gives_none = lambda _line, _day: Refused("not reached")  # noqa: E731
    monkeypatch.setattr(backfill, "_broker", lambda _home, _now: gives_none)
    monkeypatch.setattr(backfill, "_archive", gives_none)
    held_from: dict[tuple[str, str], dict[str, date]] = {("LSE", "IITU"): {"15m": OLD.date()}}
    monkeypatch.setattr(store_fill, "firsts", lambda _home: held_from)
    rig = Rig(tmp_path)
    rig.plant()
    older: list[bool] = []

    def noted(ask: Any) -> Any:
        older.append(ask.since < OLD.date())  # only older history is asked from before the store
        return rig.broker(ask)

    rig.answer = noted
    rig.run()
    assert True in older and False in older, rig.asked
    assert older == sorted(older), list(zip(rig.asked, older, strict=True))
