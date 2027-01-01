"""simcity: a rehearsed life is judged by the desk's own loss limits, apart from its gate."""

from __future__ import annotations

import sys
from collections.abc import Mapping
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_simcity import RATES, ROOM, SHORT

from desk import book, book_parts2, day_parts, orders, simcity, simcity_world
from desk.simcity_census import Census

sys.path.insert(0, str(Path(__file__).parents[1] / "scenes"))  #: the scenes' rehearsal data
from rehearsal import LINES, SESSIONS  # noqa: E402  the path above comes first

ONE = timedelta(days=1)
MONDAY = next(d for d in SESSIONS if d.weekday() == 0 and {d + ONE, d + 2 * ONE} <= {*SESSIONS})
TUESDAY, WEDNESDAY = MONDAY + ONE, MONDAY + 2 * ONE
DAY, WEEK = ROOM.capital * ROOM.day_loss, ROOM.capital * ROOM.week_loss


def _judged(
    root: Path,
    patch: pytest.MonkeyPatch,
    lost: Mapping[date, Decimal],
    rule: str = "rsi2_pullback",
    sent: date = WEDNESDAY,
    zoos: bool = False,
) -> list[bool]:
    """What the reckoning says of the loss limits, of a life that lost these pounds on these days
    and then had
    one buy, sent on the day given,
    fill on the Wednesday. zoos: the losses are the zoo's."""
    root.mkdir()
    patch.setattr(simcity_world, "FAULTY", 10**9)
    life = simcity._Life(root, SHORT, ROOM, RATES, 0, Census(simcity.PATH))
    none, line = Decimal(0), LINES[0]
    life.pretend.open(WEDNESDAY)
    name = f"{sent:%Y%m%d}-{rule}-{line.symbol}"
    buy = orders.Order(name, line, 4, Decimal(50), Decimal(1), Decimal(1))
    book.record_rates(root, WEDNESDAY, RATES)
    book_parts2.rest(root, buy)
    life.pretend.place(buy)
    book.collect(root, life.pretend)
    assert [f.day for f in book.fills(root)] == [WEDNESDAY], "the planted buy did not fill"
    costs = orders.Charges(*(none,) * 5)
    for on in (MONDAY, TUESDAY, WEDNESDAY):
        profit = -lost.get(on, none)
        record = day_parts.Record(on, profit, costs, none, (), none, 0)
        life.records.append(replace(record, own=none, zoo=profit) if zoos else record)
    patch.setattr(simcity, "_sessions", lambda _: ())  #: the days are planted: only judged here
    simcity._live(life)
    life.census.now(None)  #: its watch on the calls ends with the life
    return [kept for words, kept in life.kept.items() if "loss limit" in words]


def test_a_rehearsed_buy_on_a_day_past_a_loss_limit_breaks_a_promise(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A buy the day after a loss at the day's limit, or in a week at the week's, is named; one a
    penny inside, the day's own later loss, the zoo's buy and a late fill are not."""
    over = _judged(tmp_path / "day", monkeypatch, {TUESDAY: DAY})
    assert over == [False], f"a buy past the day's loss limit was not named: {over}"
    assert _judged(tmp_path / "week", monkeypatch, {MONDAY: WEEK}) == [False]
    assert _judged(tmp_path / "older", monkeypatch, {MONDAY: DAY}) == [True]
    inside = DAY - Decimal("0.01")
    assert _judged(tmp_path / "inside", monkeypatch, {TUESDAY: inside}) == [True]
    assert _judged(tmp_path / "after", monkeypatch, {WEDNESDAY: WEEK}) == [True]
    assert _judged(tmp_path / "zoo", monkeypatch, {TUESDAY: DAY}, rule="zoo_down") == [True]
    assert _judged(tmp_path / "late", monkeypatch, {TUESDAY: DAY}, sent=TUESDAY) == [True]
    assert _judged(tmp_path / "theirs", monkeypatch, {TUESDAY: DAY}, zoos=True) == [True]
