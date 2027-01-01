"""The store fill: every held line's stale spans asked for in turn, traded lines first."""

from __future__ import annotations

import importlib
import json
import re
import sqlite3
import threading
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import archive, backfill, bars, history_write, listing, store_depth, store_fill
from desk.lines import NO_TAX, Line
from desk.rollup import Candle
from desk.spans import Timed
from desk.store import Bar, Refused

NIGHT = datetime(2026, 11, 25, 22, 0, tzinfo=UTC)  # a Wednesday, both sessions ended: due the 25th
OLD = datetime(2026, 11, 2, 14, 30, tzinfo=UTC)
DAY_TIME, SATURDAY = datetime(2026, 11, 25, 10, tzinfo=UTC), datetime(2026, 11, 28, 10, tzinfo=UTC)


def line(symbol: str, venue: str = "US") -> Line:
    return Line(symbol, venue, "GBP" if venue == "LSE" else "USD", 1, NO_TAX)


TR, A, B, C = line("IITU", "LSE"), line("MMM"), line("AOS"), line("III", "LSE")
W, U, R = line("ABT"), line("ABBV"), line("AI3", "LSE")


@dataclass(frozen=True)
class Cell:
    line: Line
    span: str


@dataclass(frozen=True)
class Ask:
    cell: Cell
    frame: str
    since: date
    until: date


def candle(start: datetime, price: int) -> Candle:
    return Candle(start, Decimal(price), Decimal(price), Decimal(price), Decimal(price), 10, "ibkr")


def candles(ln: Line, day: date, frame: str, price: int = 100) -> list[Candle]:
    first, count = (8 * 60, 17) if ln.venue == "LSE" else (14 * 60 + 30, 13)
    step = 30 if frame == "30m" else 15
    midnight = datetime.combine(day, time(), UTC)
    return [
        candle(midnight + timedelta(minutes=first + step * k), price + k)
        for k in range(count * 30 // step)
    ]


class Rig:
    """A scratch store, a fake broker and a fake listing reader, and the call under test."""

    def __init__(self, home: Path) -> None:
        self.home, self.clock, self.pages = home, [1000.0], 1
        self.asked: list[tuple[str, str]] = []
        self.opens: list[int] = []
        self.rows: list[dict[str, Any]] = []
        self.reads: list[tuple[str, list[str]]] = []
        self.empty: set[str] = set()
        self.refuse: dict[str, str] = {}
        self.units: dict[str, int] = {}
        self.lines = {(x.venue, x.symbol): x for x in (TR, A, B, C, W, U, R)}
        mine = {(x.venue, x.symbol) for x in (A, B, C, W, U)}
        self.tiers: list[set[tuple[str, str]]] = [{("LSE", "IITU")}, mine]
        self.answer: Callable[[Ask], Any] = self.broker
        self.archive: Callable[[Line, str], Any] = lambda _ln, _sp: Refused("not reached")
        self.archived: list[tuple[str, str]] = []
        with bars.writing(self.hot, bars.Source.IBKR):
            pass  # both databases exist

    hot = property(lambda self: self.home / bars.LIVE)
    long = property(lambda self: self.home / bars.HISTORY)

    def put(
        self, path: Path, span: str, ln: Line, start: date | datetime, price: int = 100
    ) -> None:
        at = start.toordinal() if span == "daily" else int(start.timestamp())  # type: ignore[union-attr]
        with closing(sqlite3.connect(path)) as db:
            prices = [str(p) for p in (price, price * 1.3 if span == "daily" else price, price)]
            row = (ln.venue, ln.symbol, span, at, *prices, str(price), 100, "IBKR paper")
            db.execute("INSERT OR REPLACE INTO bar VALUES (?,?,?,?,?,?,?,?,?,?)", row)
            db.execute("INSERT OR IGNORE INTO held VALUES (?,?,?)", row[:3])
            db.commit()

    def plant(self) -> None:
        week = [date(2026, 11, d) for d in (16, 17, 18, 19, 20, 23, 24, 25)]
        for ln in (A, B, C, W, U):
            for day in week:
                self.put(self.long, "daily", ln, day)
        held = ((TR, ("30m", "1h", "15m")), (A, ("1h",)), (B, ("30m", "4h")), (C, ("15m",)))
        for ln, spans in (*held, (U, ("1h",)), (R, ("1h",))):
            for span in spans:
                for path in (self.long, self.hot) if span in ("30m", "15m") else (self.long,):
                    self.put(path, span, ln, OLD)
        self.put(self.long, "daily", TR, NIGHT.date())
        for ln in (TR, A, B, C, U):  # W alone holds no weekly
            self.put(self.long, "1wk", ln, datetime(2026, 11, 23, tzinfo=UTC))

    def broker(self, ask: Ask) -> Any:
        symbol = ask.cell.line.symbol
        if symbol in self.empty:
            return ()
        if symbol in self.refuse:
            return Refused(self.refuse[symbol])
        days = [ask.since + timedelta(k) for k in range((ask.until - ask.since).days)]
        recent = [
            d for d in days if d.weekday() < 5 and NIGHT.date() - timedelta(3) <= d <= NIGHT.date()
        ]
        return tuple(c for d in recent for c in candles(ask.cell.line, d, ask.frame))

    def plan(self, wants: Any, now: datetime) -> list[Ask]:
        one = [
            Ask(Cell(w.line, w.frame), w.frame, w.since or OLD.date(), now.date() + timedelta(1))
            for w in wants
        ]
        return [a for a in one for _ in range(self.pages)]

    def fetch(
        self,
        asks: list[Ask],
        answer: Callable[[Ask, Any], None],
        most: int,
        late: Callable[[], bool],
    ) -> None:
        self.opens.append(most)
        for ask in asks:
            if late():
                return
            self.asked.append((ask.cell.line.symbol, ask.frame))
            answer(ask, self.answer(ask))

    def read(self, root: Path, _now: datetime, lines: Any) -> dict[str, Any]:
        self.reads.append((root.name, [x.symbol for x in lines]))
        unit = self.units.get(root.name, 1)
        return {
            x.symbol: listing.Unlisted(x, "no security definition")
            if x.symbol == "ABBV"
            else listing.Listing(x, "1", "NASDAQ", unit, ((Decimal(0), Decimal("0.01")),))
            for x in lines
        }

    def given(self) -> store_fill.Given:
        notes = self.home / "greenkeeper-store.json"
        args = (self.lines, self.tiers, self.plan, self.fetch, 45, self.read, self.rows.append)
        return store_fill.Given(*args, notes, self.ask_archive, lambda: self.clock[0])

    def ask_archive(self, ln: Line, span: str) -> Any:
        self.archived.append((ln.symbol, span))
        return self.archive(ln, span)

    def run(self, now: datetime = NIGHT, simcity: bool = False, room: float = 3000) -> str:
        self.asked.clear()
        self.reads.clear()
        return store_fill.fill(self.home, now, self.given(), simcity, room)

    def notes(self) -> dict[str, Any]:
        return json.loads((self.home / "greenkeeper-store.json").read_text("utf-8"))  # type: ignore[no-any-return]

    def newest(self, path: Path, span: str, ln: Line) -> tuple[int, int]:
        with closing(sqlite3.connect(path)) as db:
            sql = "SELECT max(at), count(*) FROM bar WHERE venue = ? AND symbol = ? AND span = ?"
            return db.execute(sql, (ln.venue, ln.symbol, span)).fetchone()  # type: ignore[no-any-return]


@pytest.fixture(autouse=True)
def no_daily_source(monkeypatch: pytest.MonkeyPatch) -> None:
    """Neither source of a missing daily bar is reached unless a test says what it gives."""
    gives_none = lambda _line, _day: Refused("not reached")  # noqa: E731
    monkeypatch.setattr(backfill, "_broker", lambda _home, _now: gives_none)
    monkeypatch.setattr(backfill, "_archive", gives_none)


@pytest.fixture
def rig(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Rig:
    made = Rig(tmp_path)
    monkeypatch.setattr(store_fill, "firsts", lambda _home: {})  # held depth: its own test
    made.plant()
    return made


def test_traded_lines_first_then_the_ladders_then_the_rest_and_the_hour_asked_as_30m(
    rig: Rig,
) -> None:
    said = rig.run()
    order = list(dict.fromkeys(rig.asked))
    assert order == [
        ("IITU", "30m"),
        ("IITU", "15m"),
        ("III", "15m"),
        ("MMM", "30m"),
        ("AOS", "30m"),
        ("AI3", "30m"),
    ]
    assert rig.reads == [("lse", ["IITU", "III", "AI3"]), ("us", ["ABBV", "MMM", "AOS"])]
    figures = r"; lines we trade: \d+ of \d+ of their spans fresh; whole store, fresh of held: "
    spans = ", ".join(
        rf"{span} \d+ of \d+" for span in importlib.import_module("desk.store_words").SEEN
    )
    assert re.search(figures + spans + ".*; HOLES OWED: .*; store work left: ", said), said


def test_inside_a_tier_the_hour_goes_first_and_15m_has_its_turn_before_30m_has_a_second(
    rig: Rig,
) -> None:
    rig.tiers = [{("US", "AOS"), ("US", "MMM"), ("LSE", "III"), ("LSE", "IITU")}]
    rig.run()
    assert list(dict.fromkeys(s for s, _ in rig.asked)) == ["IITU", "III", "MMM", "AOS", "AI3"]


def test_a_session_is_asked_for_only_once_its_daily_bar_is_held_and_then_it_lands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The night of 14 Dec: 3,500 lines were asked for a day whose dailies came six hours later, so
    every bar was left out and the line was not asked again."""
    rig, _ = Rig(tmp_path), monkeypatch.setattr(store_fill, "firsts", lambda _home: {})
    late, before = line("ZZZ"), NIGHT.date() - timedelta(days=1)
    rig.lines, rig.tiers = {("US", "ZZZ"): late}, [set()]
    rig.put(rig.long, "daily", late, before)
    rig.put(rig.long, "30m", late, datetime.combine(before, time(20, 30), UTC))
    rig.run()
    assert rig.asked == []  # its bars reach the last daily held: nothing more can enter yet
    rig.put(rig.long, "daily", late, NIGHT.date())
    rig.run(NIGHT + timedelta(hours=8))
    assert [f for _, f in rig.asked] == ["30m"] and rig.rows[-1]["bars"] > 0
    rig.run(NIGHT + timedelta(hours=9))
    assert rig.asked == []


def test_a_missing_daily_bar_is_brought_first_and_the_short_bars_land_in_the_same_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig, _ = Rig(tmp_path), monkeypatch.setattr(store_fill, "firsts", lambda _home: {})
    late, before = line("ZZZ"), NIGHT.date() - timedelta(days=1)
    rig.lines, rig.tiers = {("US", "ZZZ"): late}, [set()]
    rig.put(rig.long, "daily", late, before)
    rig.put(rig.long, "30m", late, datetime.combine(before, time(20, 30), UTC))

    def given_day(_line: object, day: date) -> list[Bar]:
        price = Decimal(100)
        return [Bar(day, price, Decimal(130), price, price, 100)]

    monkeypatch.setattr(backfill, "_broker", lambda _home, _now: given_day)
    monkeypatch.setattr(backfill, "_archive", given_day)
    rig.run()
    assert NIGHT.date() in {bar.day for bar in bars.daily(rig.hot, late)}
    assert [frame for _, frame in rig.asked] == ["30m"]
    assert rig.rows[-1]["bars"] > 0


def test_a_day_no_source_gave_is_asked_again_though_a_later_day_landed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig, late, hole = Rig(tmp_path), line("ZZZ"), NIGHT.date() - timedelta(days=1)
    rig.lines, rig.tiers, gone = {("US", "ZZZ"): late}, [set()], {hole}
    rig.put(rig.long, "daily", late, hole - timedelta(days=1))

    def given_day(_line: object, day: date) -> list[Bar]:
        price = Decimal(100)
        return [] if day in gone else [Bar(day, price, price, price, price, 100)]

    monkeypatch.setattr(backfill, "_broker", lambda _home, _now: given_day)
    monkeypatch.setattr(backfill, "_archive", given_day)
    rig.run()
    assert hole not in {bar.day for bar in bars.daily(rig.hot, late)}
    gone.clear()
    rig.run(NIGHT + timedelta(days=1))
    assert hole in {bar.day for bar in bars.daily(rig.hot, late)}


def test_a_line_cut_short_by_the_time_is_named_and_the_next_batch_takes_the_others_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig, asked = Rig(tmp_path), list[str]()
    rig.lines, rig.tiers = {("US", s): line(s) for s in ("AAA", "ZZZ")}, [set()]
    for one in rig.lines.values():
        rig.put(rig.long, "daily", one, NIGHT.date() - timedelta(days=2))

    def slow(one: Line, _day: date) -> list[Bar]:
        asked.append(one.symbol)
        rig.clock[0] += 1300
        return []

    monkeypatch.setattr(backfill, "_broker", lambda _home, _now: slow)
    monkeypatch.setattr(backfill, "_archive", lambda _line, _day: [])
    rig.run()
    assert asked == ["AAA"] and "cut short" in rig.notes()["refused"]["US/AAA/daily"]["why"]
    rig.run()
    assert asked == ["AAA", "ZZZ"]


def test_of_two_lines_the_one_least_behind_goes_first_so_a_page_mends_most_lines(rig: Rig) -> None:
    """The first real batch, 14 Dec, spent its 25 pages on one line two years behind."""
    far, near = line("AAA"), line("ZZZ")
    rig.lines, rig.tiers = {("US", "AAA"): far, ("US", "ZZZ"): near}, [set()]
    rig.put(rig.long, "1h", far, OLD - timedelta(days=400))
    rig.put(rig.long, "1h", near, OLD)
    rig.run()
    assert [s for s, _ in rig.asked] == ["ZZZ", "AAA"]


def test_a_stale_one_minute_span_is_owed_among_the_first_four_of_forty_one_asks_of_one_tier(
    tmp_path: Path,
) -> None:
    rig, due = Rig(tmp_path), NIGHT.date()
    week, old = due - timedelta(days=due.weekday()), due - timedelta(days=1)
    coarse, fine = [line(f"L{n:02d}") for n in range(40)], line("ZZZ")
    rig.lines, rig.tiers = {("US", x.symbol): x for x in (*coarse, fine)}, [set()]
    held = {"daily": (due, True), "1wk": (week, True)}
    seen: store_fill.Seen = {("US", x.symbol): {**held, "30m": (old, False)} for x in coarse}
    seen["US", "ZZZ"] = {**held, "1m": (old, False)}
    notes: dict[str, Any] = {"quiet": {}, "asked": {}, "refused": {}, "daily": {}}
    todo = store_fill.owed(seen, {"US": due}, rig.given(), notes, due)
    asks = [(want.line.symbol, want.frame) for want in todo]
    assert len(asks) == 41 and asks.count(("ZZZ", "1m")) == 1  # nothing owed is dropped
    assert sorted(frame for _, frame in asks) == ["1m"] + ["30m"] * 40
    assert asks.index(("ZZZ", "1m")) < 4  # each kind has a turn before any has a second


def test_the_bars_land_the_hour_is_rolled_and_a_line_with_no_weekly_has_one_rolled_from_dailies(
    rig: Rig,
) -> None:
    rig.put(rig.hot, "five-minute", TR, OLD)
    rig.run()
    assert rig.newest(rig.hot, "five-minute", TR)[0] > int(OLD.timestamp())
    assert rig.newest(rig.hot, "30m", TR)[0] > int(OLD.timestamp())
    assert rig.newest(rig.long, "1h", A)[1] > 0 and rig.newest(rig.long, "1h", TR)[0] > int(
        OLD.timestamp()
    )
    assert rig.newest(rig.long, "1wk", W)[1] > 0
    assert "ABT" not in {s for s, _ in rig.asked}


def test_each_page_is_counted_and_what_the_broker_refuses_or_leaves_empty_is_kept_by_line_and_span(
    rig: Rig,
) -> None:
    why = "the broker's 200: No security definition has been found"
    rig.empty, rig.refuse = {"III"}, {"AOS": why}
    rig.run()
    row = rig.rows[-1]
    assert (row["pages"], row["with_bars"], row["empty"], row["refused"]) == (6, 4, 1, 1)
    kept = rig.notes()["refused"]
    assert kept["LSE/III/15m"] == {"why": store_fill.NONE_GIVEN, "on": "2026-11-25"}
    assert kept["US/AOS/30m"] == {"why": why, "on": "2026-11-25"}
    assert rig.notes()["quiet"]["LSE/III/15m"]["on"] == "2026-11-25"


def test_a_silent_page_is_not_kept_and_an_unlisted_line_is_noted_not_asked(rig: Rig) -> None:
    rig.refuse = {"AOS": "no answer in 120 s"}
    said = rig.run()
    assert rig.rows[-1]["silent"] == 1 and "US/AOS/30m" not in rig.notes()["refused"]
    assert "US/AOS/30m" not in rig.notes()["asked"]
    assert "no security definition" in rig.notes()["quiet"]["US/ABBV"]["why"]
    assert "ABBV" not in {s for s, _ in rig.asked} and "pages asked" in said


def test_notes_cut_short_by_a_kill_are_begun_again_and_the_next_batch_asks_nothing(
    rig: Rig,
) -> None:
    (rig.home / "greenkeeper-store.json").write_text('{"asked": {"LSE', "utf-8")
    rig.run()
    assert rig.asked and rig.notes()["asked"]
    said = rig.run(NIGHT + timedelta(minutes=1))
    assert not rig.asked and not rig.reads and "store work left: none" in said


@pytest.mark.parametrize(("days", "asked"), [(3, False), (8, True)])
def test_a_line_the_broker_gave_nothing_for_rests_seven_days(
    rig: Rig, days: int, asked: bool
) -> None:
    rig.empty = {"III"}
    rig.run()
    rig.put(rig.long, "15m", C, OLD)
    rig.put(rig.long, "daily", C, NIGHT.date() + timedelta(days=days))  # the daily came
    rig.run(NIGHT + timedelta(days=days))
    assert (("III", "15m") in rig.asked) is asked


def test_a_moment_held_in_the_live_or_the_long_database_is_never_written_over(rig: Rig) -> None:
    day = date(2026, 11, 24)
    first, second, third = (datetime.combine(day, time(8 + n), UTC) for n in range(3))
    rig.put(rig.hot, "30m", TR, first, 50)  # held in the live database
    rig.put(rig.long, "30m", TR, second, 60)  # held in the long database alone, from an old desk
    rig.put(rig.long, "daily", TR, day)
    rig.answer = lambda _: tuple(candle(m, 100) for m in (first, second, third))
    rig.run()

    def closes(path: Path) -> dict[datetime, Decimal]:
        window = (datetime.combine(day, time(), UTC), datetime.combine(day, time(23), UTC))
        return {b.start: b.close for b in bars.timed(path, TR, "30m", *window)}

    assert closes(rig.hot) == {first: Decimal(50), third: Decimal(100)}
    assert closes(rig.long) == {second: Decimal(60)}


def test_a_bar_outside_its_days_held_daily_bar_never_lands_so_a_split_or_a_wrong_unit_is_left(
    rig: Rig,
) -> None:
    """Split two for one on the 25th: the broker's bars come adjusted, the held days as traded."""
    before, split, none_held = date(2026, 11, 24), date(2026, 11, 25), date(2026, 11, 23)
    rig.put(rig.long, "daily", TR, before, 200)
    rig.put(rig.long, "daily", TR, split, 100)
    days = [datetime.combine(d, time(9), UTC) for d in (none_held, before, split)]
    rig.answer = lambda ask: tuple(candle(m, 100) for m in days) if ask.cell.line == TR else ()
    said = rig.run()
    got = bars.timed(rig.hot, TR, "30m", days[0], days[2] + timedelta(1))
    assert [b.start for b in got] == [days[2]] and "unvouched" in said
    assert rig.rows[0]["unvouched"] == 4  # two days of its 30m and of its 15m
    assert rig.notes()["refused"]["LSE/IITU/30m"]["why"] == store_fill.UNVOUCHED


def test_bars_answered_after_the_batch_ended_are_not_written_and_their_line_is_asked_again(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The asker keeps many pages open, so some are answered after a slow write ended the batch."""
    monkeypatch.setattr(store_fill, "SLOW", -1.0)  # the first write ends it

    def every(asks: list[Ask], answer: Callable[[Ask, Any], None], _m: int, _l: Any) -> None:
        for ask in asks:
            answer(ask, rig.broker(ask))

    monkeypatch.setattr(rig, "fetch", every)
    rig.run()
    row, asked = rig.rows[-1], rig.notes()["asked"]
    assert row["with_bars"] == 1 and row["silent"] == row["pages"] - 1 > 0
    assert [k for k in asked if not k.endswith("/roll")] == ["LSE/IITU/30m"]


def test_what_was_asked_is_kept_when_the_asker_breaks(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    def breaks(asks: list[Ask], answer: Callable[[Ask, Any], None], _m: int, _l: Any) -> None:
        answer(asks[0], ())
        raise OSError("the gateway went")

    monkeypatch.setattr(rig, "fetch", breaks)
    with pytest.raises(OSError, match="gateway went"):
        rig.run()
    assert rig.notes()["refused"]["LSE/IITU/30m"]["why"] == store_fill.NONE_GIVEN


def test_a_line_owed_only_a_roll_is_rolled_and_the_broker_is_asked_nothing_of_it(rig: Rig) -> None:
    rig.lines = {("US", "ABT"): W}  # its dailies are held, no weekly
    rig.run()
    assert rig.reads == [] and rig.asked == [] and rig.newest(rig.long, "1wk", W)[1] > 0


def test_a_span_filled_in_the_live_database_is_fresh_and_next_day_asked_from_there(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The writer fills the live database; the long one has the bars only once the roll copies."""
    due, wants = {"US": NIGHT.date(), "LSE": NIGHT.date()}, list[store_fill.Want]()
    rig.run()
    filled = store_fill.scan(rig.home, due)["LSE", "IITU"]
    assert filled["30m"] == filled["15m"] == (NIGHT.date(), True)

    def seen(given: Any, now: datetime) -> list[Ask]:
        wants.extend(given)
        return Rig.plan(rig, given, now)

    monkeypatch.setattr(rig, "plan", seen)
    rig.put(rig.long, "daily", TR, NIGHT.date() + timedelta(days=1))  # the next daily came
    rig.run(NIGHT + timedelta(days=1))
    assert {w.since for w in wants if w.line == TR and w.frame != "roll"} == {NIGHT.date()}


def test_a_line_short_on_its_finest_spans_is_owed_a_one_minute_and_a_five_minute_ask_and_its_two_and_ten_minute_spans_are_asked_or_rolled() -> (  # noqa: E501
    None
):  # noqa: E501
    held = dict.fromkeys(("1m", "2m", "10m", "five-minute"), (date(2026, 12, 10), False))
    frames = {frame for _, _, frame, _ in store_fill._owes(held)}
    assert {"1m", "five-minute"} <= frames and "roll" not in frames


@pytest.mark.parametrize(("newest", "rolls"), [(26, False), (27, True)])
def test_a_weekly_is_rolled_once_the_next_weeks_friday_is_held(newest: int, rolls: bool) -> None:
    held = {"daily": (date(2026, 11, newest), True), "1wk": (date(2026, 11, 16), True)}
    assert bool(store_fill._owes(held)) is rolls


def test_a_line_with_stale_one_two_five_and_ten_minute_bars_is_owed_each_of_them() -> None:
    for span in ("1m", "2m", "five-minute", "10m"):  # each alone, as a stale 15m is
        assert store_fill._owes({span: (date(2026, 12, 10), False)}), span


def test_a_held_row_with_no_bar_is_neither_owed_nor_counted(rig: Rig) -> None:
    """A roll leaves such a row for each span it looked for (1,453 weeklies on 13 Dec)."""
    with closing(sqlite3.connect(rig.long)) as db:
        db.execute("DELETE FROM bar WHERE symbol = 'AI3'")
        db.commit()
    seen = store_fill.scan(rig.home, {"US": NIGHT.date(), "LSE": NIGHT.date()})
    assert ("LSE", "AI3") not in seen and ("LSE", "IITU") in seen


@pytest.mark.parametrize(
    ("now", "simcity", "why", "open_"),
    [
        (DAY_TIME, False, "a trading day's hours", 5),
        (NIGHT, True, "SimCity runs", 5),
        (NIGHT, False, None, 45),
        (SATURDAY, False, None, 45),
    ],
)
def test_a_batch_is_small_in_a_trading_days_hours_or_beside_simcity_and_full_otherwise(
    rig: Rig, now: datetime, simcity: bool, why: str | None, open_: int
) -> None:
    assert store_fill.gentle(now, simcity) == why
    rig.run(now, simcity)
    assert rig.opens == [open_] and rig.rows[-1]["small"] == why


def test_a_small_batch_is_out_of_time_after_300_seconds_and_a_full_one_after_1200(rig: Rig) -> None:
    seen: list[bool] = []

    def stop(_asks: Any, _answer: Any, _most: int, late: Callable[[], bool]) -> None:
        seen.append(late())
        rig.clock[0] += 301
        seen.append(late())
        rig.clock[0] += 900
        seen.append(late())

    for now, simcity in ((DAY_TIME, False), (NIGHT, False)):
        rig.clock[0] = 1000.0
        seen.clear()
        store_fill.fill(rig.home, now, replace(rig.given(), fetch=stop), simcity, 3000)
        assert seen == ([False, True, True] if now == DAY_TIME else [False, False, True])
    rig.asked.clear()
    assert "the pass left no time" in rig.run(room=150) and not rig.asked  # no batch at all


def test_an_empty_page_of_a_line_that_also_gave_bars_is_kept_and_the_line_does_not_rest(
    rig: Rig,
) -> None:
    rig.pages, answers = 2, iter([True, False])
    rig.tiers = [{("LSE", "IITU")}]
    rig.answer = lambda ask: rig.broker(ask) if next(answers, False) else ()
    rig.run()
    assert rig.notes()["refused"]["LSE/IITU/30m"]["why"] == store_fill.NONE_GIVEN
    assert "LSE/IITU/30m" not in rig.notes()["quiet"] and "LSE/IITU/30m" in rig.notes()["asked"]


def test_no_archive_bar_of_a_session_still_open_enters_the_live_store_and_a_closed_ones_does(
    rig: Rig,
) -> None:
    now = datetime(2026, 11, 25, 18, 0, tzinfo=UTC)  # the US session of the 25th still open

    def bar(day: int) -> Timed:
        start, price = datetime(2026, 11, day, 16, tzinfo=UTC), Decimal(100)
        return Timed("30m", start, price, price, price, price, 5)

    rig.refuse = {"MMM": "no permission"}  # the broker gives MMM nothing: the archive is asked
    rig.put(rig.hot, "30m", A, datetime(2026, 11, 23, 15, tzinfo=UTC), 100)
    past, today = bar(24), bar(25)  # both ended by now, only one session closed
    rig.archive = lambda ln, _sp: (past, today) if ln == A else Refused("429")
    rig.run(now)
    assert ("MMM", "30m") in rig.archived
    with closing(sqlite3.connect(rig.hot)) as db:
        sql = "SELECT at FROM bar WHERE symbol='MMM' AND span='30m' AND source != 'IBKR paper'"
        kept = sorted(at for (at,) in db.execute(sql))
    assert kept == [int(past.start.timestamp())]  # the closed session's bar, never today's


def test_a_span_the_broker_cannot_give_is_filled_from_the_archive_under_its_own_source_and_never_over_a_held_moment(  # noqa: E501
    rig: Rig,
) -> None:
    day = date(2026, 11, 25)

    def at(h: int, m: int = 0) -> datetime:
        return datetime.combine(day, time(h, m), UTC)

    rig.refuse, rig.empty = {"MMM": "no permission"}, {"AOS"}
    held = at(15) - timedelta(1)  # the eve: its 30m is held, so stale for the 25th
    rig.put(rig.hot, "30m", A, held, 100)  # the broker's own bar of this moment

    def one(start: datetime, low: int, high: int) -> Timed:
        lo, hi = Decimal(low), Decimal(high)
        return Timed("30m", start, lo, hi, lo, hi, 5)

    wide = one(at(16), 100, 130)  # a daily bar holds 100 to 130: this one is in range
    out = one(at(16, 30), 100, 900)  # over the day's high
    rig.archive = lambda ln, _sp: (one(held, 100, 100), wide, out) if ln == A else Refused("429")
    rig.run()
    assert ("MMM", "30m") in rig.asked and rig.archived.count(("MMM", "30m")) == 1
    assert ("AOS", "30m") in rig.archived and ("III", "15m") not in rig.archived  # the broker gave
    with closing(sqlite3.connect(rig.hot)) as db:
        sql = "SELECT at, source FROM bar WHERE symbol='MMM' AND span='30m' AND at >= ?"
        rows = sorted(db.execute(sql, (int(held.timestamp()) - 1,)).fetchall())
    assert rows == [
        (int(held.timestamp()), "IBKR paper"),
        (int(at(16).timestamp()), "archive, backfilled"),
    ]
    assert rig.rows[0]["archived"] == 1 and rig.rows[0]["unvouched"] >= 1  # the 900 high left out
    refused = rig.notes()["refused"]
    assert refused["US/AOS/30m/archive"]["why"] == "429"  # kept with why and the date
    assert refused["US/AOS/30m/archive"]["on"] == NIGHT.date().isoformat()
    assert archive.SHORT_REACH["15m"] < archive.SHORT_REACH["1h"]  # how far back each span is asked


def test_a_known_line_that_holds_no_bar_is_counted_and_named_beside_the_fresh_figure(
    rig: Rig,
) -> None:
    with closing(sqlite3.connect(rig.long)) as db:
        db.execute("DELETE FROM bar WHERE symbol IN ('AI3', 'ABT')")
        db.commit()
    rig.lines[("US", "NEW")] = line("NEW")
    said = rig.run(room=0)
    assert "NOT WHOLE: 3 known lines hold no bar at all: LSE/AI3, US/ABT, US/NEW" in said
    rig.put(rig.long, "daily", line("ABT"), date(2026, 11, 25))
    again = rig.run(room=0)
    assert "2 known lines hold no bar at all: LSE/AI3, US/NEW;" in again
    assert "ABT" not in again


def test_a_one_minute_span_fresh_at_its_end_but_held_only_from_its_last_day_is_asked_back_to_its_sources_furthest_day(  # noqa: E501
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ANT US, 20 Dec: 1m held from 14 Dec while its source holds 30 days; never asked back."""
    monkeypatch.undo()
    rig.lines = {("LSE", "IITU"): TR}
    rig.put(rig.hot, "1m", TR, NIGHT.replace(hour=15))  # fresh at its end, nothing before
    wants: list[store_fill.Want] = []

    def seen(given: Any, now: datetime) -> list[Ask]:
        wants.extend(given)
        return Rig.plan(rig, given, now)

    monkeypatch.setattr(rig, "plan", seen)
    rig.run()
    back = [w.since for w in wants if w.line == TR and w.frame == "1m" and w.since]
    assert back and min(back) <= NIGHT.date() - timedelta(30)


def test_a_line_whose_current_one_minute_bars_start_short_of_their_sources_depth_is_asked_back_to_it(  # noqa: E501
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ANT, 20 Dec: its 1m bars were current but started 14 Dec; the source holds 30 days."""
    monkeypatch.undo()
    rig.lines = {("US", "MMM"): A}
    for day in (24, 25):
        rig.put(rig.long, "1m", A, datetime(2026, 11, day, 14, 30, tzinfo=UTC))
    wants: list[store_fill.Want] = []

    def seen(given: Any, now: datetime) -> list[Ask]:
        wants.extend(given)
        return Rig.plan(rig, given, now)

    monkeypatch.setattr(rig, "plan", seen)
    rig.run()
    assert ("MMM", "1m") in rig.asked
    assert {w.since for w in wants if w.line == A and w.frame == "1m"} == {
        NIGHT.date() - timedelta(30)
    }


def test_two_and_ten_minute_bars_begun_late_are_built_from_the_older_one_minute_bars_held(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """5QQQ, 21 Dec: ten-minute bars from 20 Nov, its one-minute bars from 29 January."""
    rig = Rig(tmp_path)
    rig.lines = {("US", "MMM"): A}
    began, late = date(2026, 10, 26), date(2026, 11, 24)
    for day in (began, late, NIGHT.date()):
        rig.put(rig.long, "daily", A, day)
        opened = datetime(day.year, day.month, day.day, 14, 30, tzinfo=UTC)
        for minute in range(10):
            rig.put(rig.hot, "1m", A, opened + timedelta(minutes=minute))
        for span in ("2m", "10m") if day != began else ():
            rig.put(rig.long, span, A, opened)
    rig.put(rig.long, "1wk", A, datetime(2026, 11, 23, tzinfo=UTC))
    rolled: list[datetime] = []
    real = history_write.roll

    def seen(path: Path, _line: object, now: datetime, since: datetime) -> int:
        rolled.append(since)
        return real(path, A, now, since)

    monkeypatch.setattr(history_write, "roll", seen)
    rig.run()

    assert rolled and min(rolled).date() <= began, "no roll reached back to the older bars"
    first = store_fill.firsts(rig.home)["US", "MMM"]
    assert (first["2m"], first["10m"]) == (began, began)


def test_two_and_ten_minute_bars_held_only_as_deep_as_the_one_minute_are_asked_back_to_their_own_sources_depth(  # noqa: E501
    tmp_path: Path,
) -> None:
    """The one-minute source holds 30 days, the 2m and 10m sources 60: a roll never reaches them."""
    today, key, due = date(2026, 12, 21), ("US", "MMM"), date(2026, 12, 18)
    month, furthest, deep = today - timedelta(30), today - timedelta(60), store_depth.BROKER_FROM
    rig = Rig(tmp_path)
    seen = {key: {span: (due, True) for span in ("1m", "2m", "five-minute", "10m", "daily")}}

    def asked(two_and_ten: date) -> dict[str, date | None]:
        first = {"1m": month, "2m": two_and_ten, "five-minute": deep, "10m": two_and_ten}
        notes: dict[str, dict[str, str]] = {"quiet": {}, "asked": {}}
        wants = store_fill.owed(seen, {"US": due}, rig.given(), notes, today, {key: first})
        return {want.frame: want.since for want in wants if want.frame != "roll"}

    assert asked(furthest) == {}  # each as deep as its source: nothing is owed
    assert asked(month) == {"2m": furthest, "10m": furthest}


def test_the_store_fill_keeps_no_turn_record_itself_and_tells_the_turns_home_which_kind_of_ask_it_finished(  # noqa: E501
) -> None:
    """22 Dec: the fill read the turn in one place and wrote it in two, each its own way."""
    source = Path(store_fill.__file__).read_text("utf-8")
    assert '["asked"]' not in source, "the store fill reads or writes the turn record itself"
    turns = importlib.import_module("desk.store_turns")
    name, last = "US/ABT/1m", NIGHT.date()
    notes: dict[str, Any] = {"asked": {}}
    assert not turns.taken(notes, turns.NEWEST, name, last)
    turns.mark(notes, [turns.NEWEST], name, last)
    assert turns.taken(notes, turns.NEWEST, name, last)  # taken for that session
    assert not turns.taken(notes, turns.NEWEST, name, last + timedelta(1))  # free for the next
    assert notes == {"asked": {name: f"to {last}"}}  # the record on disk reads as it did
    with pytest.raises(ValueError, match="told kind"):  # a turn marked for no kind, or an unknown
        turns.mark(notes, ["middle"], name, last)
    turns.mark(notes, [turns.OLDER], name, last)  # each kind its own record
    assert notes == {"asked": {name: f"to {last}", f"{name} older": f"to {last}"}}


def test_a_line_asked_for_its_newest_bars_by_a_small_batch_is_asked_back_to_its_sources_depth_by_the_next(  # noqa: E501
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """21 Dec: a batch with room for the newest bars only used up the older ask's turn too."""
    monkeypatch.undo()
    rig.lines = {("US", "ABT"): W}
    for day in (23, 24):  # one session behind, begun two days before: a month of older bars owed
        rig.put(rig.long, "1m", W, datetime(2026, 11, day, 14, 30, tzinfo=UTC))
    wants: list[store_fill.Want] = []

    def seen(given: Any, now: datetime) -> list[Ask]:
        wants.extend(given)
        return Rig.plan(rig, given, now)

    monkeypatch.setattr(rig, "plan", seen)
    monkeypatch.setattr(store_fill, "PAGES_PER_MINUTE", 0)  # a batch of one page
    rig.run()
    assert rig.asked == [("ABT", "1m")]  # the newest bars alone, its kind told to the turns home
    assert "US/ABT/1m" in rig.notes()["asked"] and "US/ABT/1m older" not in rig.notes()["asked"]
    monkeypatch.setattr(store_fill, "PAGES_PER_MINUTE", 60)
    wants.clear()
    rig.run(NIGHT + timedelta(minutes=1))
    assert rig.asked == [("ABT", "1m")], "the older bars lost their turn to the newest ask"
    assert {w.since for w in wants if w.frame == "1m"} == {
        NIGHT.date() - timedelta(30)
    }  # planned, asked
    rig.run(NIGHT + timedelta(minutes=2))
    assert not rig.asked  # each of the two asked once for the session, no more


def test_a_fetch_that_never_returns_is_given_up_at_the_batchs_time(rig: Rig) -> None:
    def stuck(*_: Any) -> None:
        rig.clock[0] += 100_000
        threading.Event().wait()

    rig.fetch = stuck  # type: ignore[method-assign,assignment]
    said: list[str] = []
    worker = threading.Thread(target=lambda: said.append(rig.run()), daemon=True)
    worker.start()
    worker.join(10)
    assert not worker.is_alive(), "the batch never returned"
    assert "a fetch cut at its time" in said[0] and "asked" in rig.notes()


def test_a_second_store_pass_searches_for_holes_only_after_the_day_the_first_checked(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    told: list[date | None] = []
    real = store_fill.holes

    def counted(home: Path, since: date | None = None) -> Any:
        told.append(since)
        return real(home, since)

    monkeypatch.setattr(store_fill, "holes", counted)
    rig.run()
    rig.run(NIGHT + timedelta(days=1))
    assert told[0] is None and told[-1] == NIGHT.date() - timedelta(1)


def test_a_kept_hole_no_source_fills_never_holds_the_hole_search_back_and_a_later_hole_is_still_found(  # noqa: E501 - the check is named by the card
    tmp_path: Path,
) -> None:
    rig, quarter = Rig(tmp_path), time(14, 30)  # 26 Dec: a kept hole held every search back
    for day in [date(2026, 11, d) for d in (16, 17, 18, 19, 20, 23, 24, 25)]:
        rig.put(rig.long, "daily", W, day)
        if day.day not in (18, 23):  # two holes in the quarter hours: the 18th and the 23rd
            rig.put(rig.long, "15m", W, datetime.combine(day, quarter, UTC))
    notes = {"holes": dict(day="2026-11-17", found=[["US", "ABT", "15m", "2026-11-18"]])}
    owed = {("US", "ABT"): {"15m": date(2026, 11, 18)}}
    assert store_fill._holes_kept(rig.home, notes, NIGHT) == owed  # still owed
    assert notes["holes"]["day"] == "2026-11-24", "a kept hole held the next search back"
    rig.put(rig.long, "15m", W, datetime.combine(date(2026, 11, 18), quarter, UTC))  # filled
    later = {("US", "ABT"): {"15m": date(2026, 11, 23)}}
    assert store_fill._holes_kept(rig.home, notes, NIGHT) == later  # the later hole is found


def test_the_store_batchs_words_name_each_hole_still_owed_or_say_none(tmp_path: Path) -> None:
    rig, quarter = Rig(tmp_path), time(14, 30)  # his 24 Dec: each gap and hole named
    for day in [date(2026, 11, d) for d in (16, 17, 18, 19, 20, 23, 24, 25)]:
        rig.put(rig.long, "daily", W, day)
        if day.day != 18:  # one hole in the quarter hours: the 18th
            rig.put(rig.long, "15m", W, datetime.combine(day, quarter, UTC))
    said = rig.run(room=0)
    assert "HOLES OWED: 1: US/ABT 15m from 2026-11-18" in said
    rig.put(rig.long, "15m", W, datetime.combine(date(2026, 11, 18), quarter, UTC))
    again = rig.run(room=0)
    assert "HOLES OWED: none" in again and "US/ABT 15m from" not in again


def test_a_runaway_read_of_both_stores_stops_by_name(tmp_path: Path, monkeypatch: Any) -> None:
    for name in (bars.LIVE, bars.HISTORY):
        sqlite3.connect(tmp_path / name).close()
    monkeypatch.setattr(store_fill, "READ_SECONDS", 1.0)
    endless = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT max(i) FROM n"
    with pytest.raises(TimeoutError, match=bars.LIVE):
        store_fill._both(tmp_path, endless)


@pytest.mark.parametrize("mute", ["IITU", "every line"])
def test_a_batchs_record_tells_the_seconds_its_pages_took_and_the_pages_a_minute(
    rig: Rig, mute: str
) -> None:
    """RB-700: the speed is kept on every batch; a page never answered is not counted."""

    def slow(ask: Ask) -> Any:
        rig.clock[0] += 2.0
        silent = mute in ("every line", ask.cell.line.symbol)
        why = "no answer in time" if mute == "IITU" else "the broker was not asked: down"
        return Refused(why) if silent else rig.broker(ask)

    rig.answer = slow
    said, row = rig.run(), rig.rows[-1]
    heard = sum(mute not in ("every line", symbol) for symbol, _ in rig.asked)
    assert len(rig.asked) > heard, "no page went unanswered"
    if not heard:
        assert not {"fetch_seconds", "pages_a_minute"} & row.keys(), row
        assert "a minute" not in said, said
        return
    speed = round(heard * 30 / len(rig.asked))
    assert (row.get("fetch_seconds"), row.get("pages_a_minute")) == (2.0 * len(rig.asked), speed)
    assert f"{speed} pages a minute" in said, said


@pytest.mark.parametrize("took", [0, 3])  # a quick roll, and one slow enough to rest its line
def test_a_roll_owed_is_made_though_the_asks_overfill_the_batch_and_use_all_its_time(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, took: int
) -> None:
    rig.lines, rig.pages = {("US", "MMM"): A, ("US", "ABT"): W}, 9000  # ABT owes only a weekly
    real, at = history_write.roll, vars(rig)["clock"]  # Any: append is run for its effect
    monkeypatch.setattr(history_write, "roll", lambda *a: at.append(at.pop() + took) or real(*a))
    rig.answer = lambda _ask: at.append(at.pop() + 5000) or ()  # a page uses all its time
    rig.run()
    assert rig.newest(rig.long, "1wk", W)[1] > 0 and {s for s, _ in rig.asked} == {"MMM"}
    assert ("US/ABT/roll" in rig.notes()["quiet"]) == bool(took)
