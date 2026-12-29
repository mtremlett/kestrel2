"""The pulled bars let into the database: kept under the broker's source, none from a refusal."""

from __future__ import annotations

import socket
import sqlite3
import time as clocks
from collections.abc import Iterable, Iterator
from contextlib import closing, contextmanager
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from desk import (
    backfill,
    bars,
    bars_read,
    collector,
    conformance_tape,
    history,
    history_write,
    listing,
    paper,
    venues,
)
from desk import keeper as rounds
from desk.history_write import clashes, deep, deep_pass, green, held, keeper, main, roll
from desk.lines import LINES, POLLED_LINES, TRADED, Line
from desk.rollup import Candle
from desk.spans import EPOCH
from desk.store import Bar, Refused

STEP = ((Decimal(0), Decimal("0.01")),)
LINE = next(line for line in LINES if line.symbol == "VUAG")
PRICE = Decimal("110.5")


def test_a_pulled_answer_lands_under_the_brokers_source_and_a_refusal_adds_nothing(
    tmp_path: Path,
) -> None:
    live, keep = tmp_path / bars.LIVE, keeper(tmp_path / bars.LIVE, {"VUAG": 1})
    day = Bar(date(2026, 11, 12), PRICE, PRICE, PRICE, PRICE, 7)
    assert keep(LINE, "1d", Refused("none")) == 0 and not live.exists()
    assert keep(LINE, "1d", (day,)) == 1 and keep(LINE, "1d", (day,)) == 1
    assert bars.daily(live, LINE) == (day,)
    assert bars.sources(live, LINE, bars.DAILY) == {bars.Source.IBKR: 1}
    start = datetime(2026, 11, 12, 9, 30, tzinfo=UTC)
    candle = Candle(start, PRICE, PRICE, PRICE, PRICE, 3, "ibkr")
    assert keep(LINE, "5m", (candle,)) == 1 and keep(LINE, "30m", (candle,)) == 1
    assert bars.five(live, LINE, start, datetime(2026, 11, 13, tzinfo=UTC))[0].volume == 3
    assert bars.timed(live, LINE, "30m", start, datetime(2026, 11, 13, tzinfo=UTC))[0].volume == 3
    with pytest.raises(ValueError, match="mark"):
        keep(LINE, "4h", (candle,))


def test_a_day_in_pence_among_pounds_never_lands_through_a_pull_and_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    live, keep = tmp_path / bars.LIVE, keeper(tmp_path / bars.LIVE, {"VUAG": 1})
    first, odd, last = (Bar(date(2026, 11, d), PRICE, PRICE, PRICE, PRICE, 7) for d in (10, 11, 12))
    big = PRICE * 100
    pence = Bar(odd.day, big, big, big, big, 7)
    assert keep(LINE, "1d", (first, last)) == 2
    assert keep(LINE, "1d", (pence,)) == 0 and bars.daily(live, LINE) == (first, last)
    named = capsys.readouterr().err
    assert all(word in named for word in ("VUAG", "2026-11-11", "IBKR paper")), named
    with bars.writing(live, bars.Source.ARCHIVE) as door:  # the archive's door too
        door.daily(LINE, [pence])
    assert bars.daily(live, LINE) == (first, last) and "2026-11-11" in capsys.readouterr().err
    assert keep(LINE, "1d", (odd,)) == 1 and bars.daily(live, LINE) == (first, odd, last)


def test_a_keeper_round_lands_while_a_greenkeeper_write_is_in_flight(tmp_path: Path) -> None:
    live, start = tmp_path / bars.LIVE, datetime(2026, 11, 12, 9, 30, tzinfo=UTC)
    five = bars.Five(start, PRICE, PRICE, PRICE, PRICE, 3)
    day = Bar(date(2026, 11, 12), PRICE, PRICE, PRICE, PRICE, 7)
    bars.keep(live, {LINE: [five]}, bars.Source.IBKR)  # the store is made
    with bars.writing(live, bars.Source.IBKR) as pull:  # the greenkeeper's write, still in flight
        pull.days(LINE, [day])
        later = bars.Five(start + timedelta(minutes=5), PRICE, PRICE, PRICE, PRICE, 4)
        assert bars.keep(live, {LINE: [later]}, bars.Source.IBKR) == {LINE: ()}
    assert [b.volume for b in bars.five(live, LINE, start, start + timedelta(hours=1))] == [3, 4]
    assert bars.daily(live, LINE) == (day,)


def test_what_the_database_holds_from_the_broker_is_done_and_the_command_stops_in_a_round(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert held(tmp_path / bars.LIVE, [LINE]) == set()
    keeper(tmp_path / bars.LIVE, {"VUAG": 1})(
        LINE, "1d", (Bar(date(2026, 11, 12), PRICE, PRICE, PRICE, PRICE, 7),)
    )
    assert held(tmp_path / bars.LIVE, [LINE]) == {(LINE, "1d")}
    assert (LINE, "1d") not in history.plan([LINE], held(tmp_path / bars.LIVE, [LINE]))
    first = datetime.combine(date(2026, 11, 16), conformance_tape.ROUNDS[0][0], UTC)
    assert main(tmp_path, first + timedelta(minutes=10), ["3"]) == 1
    assert "desk round" in capsys.readouterr().err


def test_a_line_the_broker_lists_no_unit_for_is_named_as_a_fault_never_left_out_silently(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def none_listed(*_: Any) -> dict[str, listing.Unlisted]:
        return {line.symbol: listing.Unlisted(line, "no unit") for line in POLLED_LINES}

    monkeypatch.setattr(listing, "kept", none_listed)
    monkeypatch.setattr(history, "run", lambda asks, *_, **__: len(asks))  # never the gateway
    assert main(tmp_path, datetime(2026, 11, 14, 12, tzinfo=UTC), []) == 0
    err = capsys.readouterr().err.splitlines()
    assert err == [f"FAULT {line.symbol}: no unit" for line in POLLED_LINES] and err


def test_a_pass_whose_gateway_refuses_the_first_ask_makes_no_other_and_names_the_gateway_down(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    dialled: list[object] = []

    def refuse(*args: Any, **_: Any) -> None:
        dialled.append(args)
        raise ConnectionRefusedError("nothing listens at 4002")

    monkeypatch.setattr(socket, "create_connection", refuse)
    assert main(tmp_path, datetime(2026, 11, 14, 12, tzinfo=UTC), []) == 0
    due = len(POLLED_LINES) * len(history.PULLED)
    assert len(dialled) == 1
    assert capsys.readouterr().err == (
        f"FAULT the gateway is down (nothing listens at 4002): {due} cells left untouched\n"
    )
    assert held(tmp_path / bars.LIVE, POLLED_LINES) == set()
    both = {line.symbol: listing.Listing(line, "1", "SMART", 1, STEP) for line in POLLED_LINES}
    monkeypatch.setattr(listing, "kept", lambda *_: both)  # a gateway that answers
    day = Bar(date(2026, 11, 12), PRICE, PRICE, PRICE, PRICE, 7)
    monkeypatch.setattr(
        history,
        "run",
        lambda asks, keep, *_, **__: [
            keep(line, "1d", (day,)) for line, frame in asks if frame == "1d"
        ]
        and len(asks),
    )
    assert main(tmp_path, datetime(2026, 11, 14, 12, tzinfo=UTC), []) == 0
    assert capsys.readouterr().out.startswith(f"{due} asks made, 0 to go")


def test_the_history_pull_asks_and_writes_every_polled_line_studied_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    studied = next(line for line in POLLED_LINES if line not in TRADED)
    step = ((Decimal(0), Decimal("0.01")),)
    both = {line.symbol: listing.Listing(line, "1", "SMART", 1, step) for line in (LINE, studied)}
    asked: list[Line] = []

    def fake_run(asks: Any, keep: Any, *_: Any, **__: Any) -> int:
        asked.extend(line for line, _ in asks)
        for line, frame in asks:
            if frame == "1d":
                keep(line, frame, (Bar(date(2026, 11, 12), PRICE, PRICE, PRICE, PRICE, 7),))
        return len(asks)

    monkeypatch.setattr(listing, "kept", lambda _root, _now, lines, *_: {
        line.symbol: both[line.symbol] for line in lines if line.symbol in both})  # fmt: skip
    monkeypatch.setattr(history, "run", fake_run)
    assert main(tmp_path, datetime(2026, 11, 14, 12, tzinfo=UTC), []) == 0
    assert {line.symbol for line in asked} == {"VUAG", studied.symbol}
    live = tmp_path / bars.LIVE
    assert {(LINE, "1d"), (studied, "1d")} <= held(live, [LINE, studied])


def test_a_pulled_bar_is_turned_from_the_brokers_unit_into_the_lines_currency(
    tmp_path: Path,
) -> None:
    pence = Bar(date(2026, 11, 12), PRICE, PRICE, PRICE, PRICE, 7)
    keeper(tmp_path / bars.LIVE, {"VUAG": 100})(LINE, "1d", (pence,))
    assert bars.daily(tmp_path / bars.LIVE, LINE)[0].close == Decimal("1.105")
    with pytest.raises(KeyError):
        keeper(tmp_path / bars.LIVE, {})(LINE, "1d", (pence,))


def test_hourly_four_hourly_and_weekly_bars_are_rolled_never_over_a_pulled_one(
    tmp_path: Path,
) -> None:
    live, keep = tmp_path / bars.LIVE, keeper(tmp_path / bars.LIVE, {"VUAG": 1})
    open_ = datetime(2026, 11, 12, 8, 0, tzinfo=UTC)  # a London session, 08:00 to 16:30
    halves = tuple(
        Candle(open_ + timedelta(minutes=30 * n), PRICE, PRICE, PRICE, PRICE, 1, "ibkr")
        for n in range(17)
    )
    days = tuple(Bar(date(2026, 11, d), PRICE, PRICE, PRICE, PRICE, 5) for d in range(9, 14))
    keep(LINE, "30m", halves[1:])  # the opening half hour is missing: no 08:00 hour, no 4h bar
    keep(LINE, "1d", days)
    assert (
        roll(live, LINE, open_ + timedelta(days=1)) == 8 + 2 + 1
    )  # 1h 09-16, 4h 12 and 16, a week
    keep(LINE, "1h", (Candle(open_ + timedelta(hours=1), PRICE, PRICE, PRICE, PRICE, 99, "ibkr"),))
    assert clashes(live, LINE, open_ + timedelta(days=1)) == []  # same prices: no fault
    other = Candle(open_ + timedelta(hours=2), PRICE, PRICE, PRICE, PRICE + 1, 99, "ibkr")
    keep(LINE, "1h", (other,))
    assert clashes(live, LINE, open_ + timedelta(days=1)) == [
        "VUAG 1h 2026-11-12 10:00: rolled and held differ"
    ]
    assert roll(live, LINE, open_ + timedelta(days=1)) == 0
    assert bars.sources(live, LINE, "1h") == {bars.Source.IBKR: 2, bars.Source.ROLLUP_30M: 6}
    assert bars.sources(live, LINE, "1wk") == {bars.Source.ROLLUP_1D: 1}


def test_fifteen_and_thirty_minute_bars_are_rolled_from_whole_five_minute_runs(
    tmp_path: Path,
) -> None:
    live, keep = tmp_path / bars.LIVE, keeper(tmp_path / bars.LIVE, {"VUAG": 1})
    open_ = datetime(2026, 11, 12, 8, 0, tzinfo=UTC)
    fives = tuple(
        Candle(open_ + timedelta(minutes=5 * n), PRICE, PRICE, PRICE, PRICE, 1, "ibkr")
        for n in range(12)
        if n != 4  # 08:20 is missing: no 08:15 quarter, no 08:00 half hour
    )
    keep(LINE, "5m", fives)
    assert roll(live, LINE, open_ + timedelta(days=1)) == 3 + 1  # quarters 08:00 30 45; half 08:30
    assert bars.sources(live, LINE, "15m") == {bars.Source.ROLLUP_5M: 3}
    assert bars.timed(live, LINE, "30m", open_, open_ + timedelta(hours=1))[0].volume == 6


def test_two_and_ten_minute_bars_are_rolled_from_whole_one_minute_runs(tmp_path: Path) -> None:
    live, keep = tmp_path / bars.LIVE, keeper(tmp_path / bars.LIVE, {"VUAG": 1})
    open_ = datetime(2026, 11, 12, 8, 0, tzinfo=UTC)
    ones = tuple(
        Candle(open_ + timedelta(minutes=n), PRICE, PRICE, PRICE, PRICE, 1, "ibkr")
        for n in range(10)
        if n != 3  # 08:03 is missing: no 08:02 pair, no 08:00 ten
    )
    keep(LINE, "1m", ones)
    roll(live, LINE, open_ + timedelta(days=1))
    assert bars.sources(live, LINE, "2m") == {bars.Source.ROLLUP_1M: 4}
    assert not bars.sources(live, LINE, "10m")


def test_five_minute_bars_are_rolled_from_whole_one_minute_runs_and_a_held_one_stays(
    tmp_path: Path,
) -> None:
    live, keep = tmp_path / bars.LIVE, keeper(tmp_path / bars.LIVE, {"VUAG": 1})
    open_ = datetime(2026, 11, 12, 8, 0, tzinfo=UTC)
    keep(LINE, "1m", tuple(
        Candle(open_ + timedelta(minutes=n), PRICE, PRICE, PRICE, PRICE, 1, "ibkr")
        for n in range(10) if n != 7))  # fmt: skip
    roll(live, LINE, open_ + timedelta(days=1))
    fives = bars.five(live, LINE, open_, open_ + timedelta(hours=1))
    assert [(b.start, b.volume) for b in fives] == [(open_, 5)]


def test_the_keepers_round_reads_and_tells_only_its_recent_window(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    live, keep = tmp_path / bars.LIVE, keeper(tmp_path / bars.LIVE, {"VUAG": 1})
    old, now = datetime(2025, 11, 12, 8, tzinfo=UTC), datetime(2026, 11, 12, 18, tzinfo=UTC)
    for day in (old, now.replace(hour=8)):
        keep(LINE, "5m", tuple(Candle(day + timedelta(minutes=5 * n), PRICE, PRICE, PRICE, PRICE,
                                      1, "ibkr") for n in range(24)))  # fmt: skip
    keep(LINE, "1d", (Bar(now.date(), PRICE, PRICE, PRICE, PRICE, 5),))
    keep(LINE, "15m", (Candle(old, PRICE, PRICE, PRICE, PRICE + 1, 9, "ibkr"),))  # an old clash
    firsts: list[int] = []
    reading = bars_read.Reads._read

    def counted(
        self: Any, path: Path, line: Line, span: str, first: int, *rest: int | str
    ) -> list[object]:
        firsts.extend([first] * (span != bars.DAILY))
        return list(reading(self, path, line, span, first, *rest))  # type: ignore[arg-type]

    monkeypatch.setattr(bars_read.Reads, "_read", counted)
    told = rounds.rolled(live, [LINE], now)  # the 5-minute round, as the keeper takes it
    assert firsts and min(firsts) >= (now - timedelta(weeks=3) - EPOCH).total_seconds()
    assert not [t for t in told if t.startswith("FAULT")]  # the year-old clash is not told again
    assert rounds.rolled(live, [LINE], now) == []  # the window rolled again: nothing new lands
    assert clashes(live, LINE, now) == ["VUAG 15m 2025-11-12 08:00: rolled and held differ"]


def test_the_archive_never_replaces_a_day_the_broker_holds_but_fills_the_day_it_lacks(
    tmp_path: Path,
) -> None:
    live, other = tmp_path / bars.LIVE, PRICE + 3
    keeper(live, {"VUAG": 1})(LINE, "1d", (Bar(date(2026, 11, 20), PRICE, PRICE, PRICE, PRICE, 7),))
    with bars.writing(live, bars.Source.ARCHIVE) as round_:
        round_.daily(LINE, [Bar(date(2026, 11, 19), other, other, other, other, 9),
                            Bar(date(2026, 11, 20), other, other, other, other, 90)])  # fmt: skip
    assert [(b.day.day, b.close, b.volume) for b in bars.daily(live, LINE)] == [
        (19, other, 9), (20, PRICE, 7)]  # fmt: skip
    assert bars.sources(live, LINE, bars.DAILY) == {bars.Source.IBKR: 1, bars.Source.ARCHIVE: 1}
    with sqlite3.connect(bars.files(live)[bars.DAILY]) as raw:
        assert raw.execute("SELECT count(*) FROM correction").fetchone() == (0,)


def test_a_weekly_follows_its_restated_days_but_a_pulled_weekly_stays(tmp_path: Path) -> None:
    live, keep, at = (
        tmp_path / bars.LIVE,
        keeper(tmp_path / bars.LIVE, {"VUAG": 1}),
        datetime(2026, 11, 20, 18, tzinfo=UTC),
    )
    days = [Bar(date(2026, 11, d), PRICE, PRICE, PRICE, PRICE, 5) for d in range(16, 21)]
    keep(LINE, "1d", tuple(days))
    assert roll(live, LINE, at) == 1
    days[4] = Bar(date(2026, 11, 20), PRICE, PRICE, PRICE, PRICE + 1, 5)  # a fresh source restates
    keep(LINE, "1d", (days[4],))
    assert clashes(live, LINE, at) == ["VUAG 1wk 2026-11-16 00:00: rolled and held differ"]
    assert roll(live, LINE, at) == 1 and clashes(live, LINE, at) == []
    assert bars.timed(live, LINE, "1wk", at - timedelta(days=9), at)[0].close == PRICE + 1
    pulled = Candle(datetime(2026, 11, 23, tzinfo=UTC), PRICE, PRICE, PRICE, PRICE, 9, "ibkr")
    keep(LINE, "1wk", (pulled,))
    days[4] = Bar(date(2026, 11, 20), PRICE, PRICE, PRICE, PRICE + 2, 5)
    keep(LINE, "1d", (days[4],))
    roll(live, LINE, at + timedelta(days=4))
    assert bars.sources(live, LINE, "1wk")[bars.Source.IBKR] == 1


def test_a_split_in_the_sessions_closing_price_is_one_finding_and_the_brokers_bar_stands(
    tmp_path: Path,
) -> None:
    live, keep = tmp_path / bars.LIVE, keeper(tmp_path / bars.LIVE, {"VUAG": 1})
    last = datetime(2026, 11, 12, 16, 25, tzinfo=UTC)  # the London session closes at 16:30
    ones = tuple(Candle(last + timedelta(minutes=n), PRICE, PRICE, PRICE, PRICE, 1, "ibkr")
                 for n in range(5))  # fmt: skip
    keep(LINE, "1m", ones)
    keep(LINE, "5m", (Candle(last, PRICE, PRICE, PRICE, PRICE + Decimal("0.01"), 5, "ibkr"),))
    at = last + timedelta(hours=1)
    assert clashes(live, LINE, at) == [
        "VUAG 5m 2026-11-12 16:25: closing price split, the broker's bar stands"
    ]
    assert roll(live, LINE, at) >= 0 and bars.five(live, LINE, last, at)[
        0
    ].close == PRICE + Decimal("0.01")
    keep(LINE, "5m", (Candle(last, PRICE, PRICE + 1, PRICE, PRICE, 5, "ibkr"),))
    assert clashes(live, LINE, at) == ["VUAG 5m 2026-11-12 16:25: rolled and held differ"]


def test_a_roll_holds_the_write_lock_for_one_batch_never_for_the_whole_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The greenkeeper rolls a line's whole history (O205): one round for all of it held the short
    database for minutes, so every keeper round beside it failed. Each round holds a batch."""
    live, keep = tmp_path / bars.LIVE, keeper(tmp_path / bars.LIVE, {"VUAG": 1})
    open_ = datetime(2026, 11, 12, 8, 0, tzinfo=UTC)
    keep(LINE, "1m", tuple(
        Candle(open_ + timedelta(minutes=n), PRICE, PRICE, PRICE, PRICE, 1, "ibkr")
        for n in range(30)))  # fmt: skip
    monkeypatch.setattr("desk.history_write.BATCH", 2)
    sizes: list[int] = []
    write = bars.Round._write

    def spy(self: bars.Round, put: str, line: Line, span: str, given: Iterable[Any]) -> int:
        batch = list(given)
        sizes.append(len(batch))
        return write(self, put, line, span, batch)

    monkeypatch.setattr(bars.Round, "_write", spy)
    assert roll(live, LINE, open_ + timedelta(days=1)) > 6
    assert max(sizes) <= 2
    assert len(bars.five(live, LINE, open_, open_ + timedelta(hours=1))) == 6


def test_a_greenkeeper_pass_never_holds_the_long_database_between_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The greenkeeper read every line's whole history for its faults, then all of them again to
    roll them (chat 507: 3,300 s in `bars.daily`, keeper rounds queued behind it). A line's read
    and write end before the next line's begin, its history read once a pass, the database free."""
    live, other = tmp_path / bars.LIVE, next(line for line in LINES if line.symbol == "ISF")
    days = tuple(Bar(date(2026, 11, d), PRICE, PRICE, PRICE, PRICE, 5) for d in range(16, 21))
    for line in (LINE, other):
        keeper(live, {line.symbol: 1})(line, "1d", days)
    reads: list[str] = []
    reading = bars_read.Reads._read

    def beside(self: Any, path: Path, line: Line, span: str, *rest: Any) -> list[Any]:
        if span == bars.DAILY:  # a line's whole daily history: the greenkeeper's read of a line
            reads.append(line.symbol)
            with closing(sqlite3.connect(bars.files(live)[bars.DAILY], timeout=0)) as writer:
                writer.execute("BEGIN IMMEDIATE")  # a keeper round's write never waits on it
                weeks = writer.execute("SELECT count(*) FROM bar WHERE span = '1wk'").fetchone()
                writer.rollback()
            assert weeks == (len(reads) - 1,), f"{line.symbol} read before the last line landed"
        return list(reading(self, path, line, span, *rest))

    monkeypatch.setattr(bars_read.Reads, "_read", beside)
    assert green(live, [LINE, other], datetime(2026, 11, 20, 18, tzinfo=UTC)) == (2, [])
    assert reads == ["VUAG", "ISF"]


def test_a_greenkeeper_pass_past_its_limit_stops_and_names_the_lines_it_did_not_reach(
    tmp_path: Path,
) -> None:
    """A slow store added its reads up until the runner killed the job at 3300 s with the rest
    unsaid. The pass takes one deadline: past it no line begins, each left is named a fault."""
    live, other = tmp_path / bars.LIVE, next(line for line in LINES if line.symbol == "ISF")
    days = tuple(Bar(date(2026, 11, d), PRICE, PRICE, PRICE, PRICE, 5) for d in range(16, 21))
    for line in (LINE, other):
        keeper(live, {line.symbol: 1})(line, "1d", days)
    ticks = iter([0.0, 5.0, 11.0, 99.0])  # start, first line in time, second line past the limit
    got = green(
        live, [LINE, other], datetime(2026, 11, 20, 18, tzinfo=UTC), 10.0, lambda: next(ticks)
    )
    assert got == (1, ["not reached: ISF"])


def test_a_greenkeeper_roll_reads_only_the_days_since_its_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """O359: each roll read a line's WHOLE daily history and kept the days since its start, so a
    pass grew with the line's years (3,300 s in `Reads._read`, 8 Dec). Counted at its door:
    a roll from a recent Monday reads no row older than it, however long the line's past."""
    live, now = tmp_path / bars.LIVE, datetime(2026, 11, 20, 18, tzinfo=UTC)
    first = date(2000, 1, 3)  # a long database's line: 27 years of days
    days = [first + timedelta(n) for n in range((now.date() - first).days)]
    keeper(live, {"VUAG": 1})(LINE, "1d", tuple(Bar(d, PRICE, PRICE, PRICE, PRICE, 5)
                                                for d in days if d.weekday() < 5))  # fmt: skip
    since, read = datetime(2026, 11, 2, tzinfo=UTC), list[date]()
    reading = bars_read.Reads._read

    def counted(self: Any, path: Path, line: Line, span: str, *rest: Any) -> list[Any]:
        rows = list(reading(self, path, line, span, *rest))
        read.extend(date.fromordinal(r[0]) if span == bars.DAILY else
                    (EPOCH + timedelta(seconds=r[0])).date() for r in rows)  # fmt: skip
        return rows

    monkeypatch.setattr(bars_read.Reads, "_read", counted)
    assert roll(live, LINE, now, since) == 2  # the two whole weeks since its start, built
    assert read and min(read) >= since.date()
    assert len(read) == 14  # the two weeks' days since its start, never the 7,000 before


AAPL = next(line for line in POLLED_LINES if line.symbol == "AAPL")
NVDA = next(line for line in POLLED_LINES if line.symbol == "NVDA")
SAT = datetime(2026, 11, 14, 12, tzinfo=UTC)


def pretend(asked: list[date], silent: str = "") -> Any:
    """A broker holding three years of five-minute bars (six a weekday, from 14:30 UTC): the deep
    page's answer, each page asked noted."""

    def page(line: Line, frame: str, end: date, *_: Any) -> Any:
        if line.symbol == silent:
            raise history.Unheard(f"{line.symbol}: no {frame} bars heard")
        asked.append(end)
        days = (end - timedelta(n) for n in range(1, history.DEEP_REACH[frame] + 1))
        return tuple(
            Candle(
                datetime.combine(d, time(14, 30 + 5 * i), UTC),
                PRICE,
                PRICE,
                PRICE,
                PRICE,
                1,
                "ibkr",
            )
            for d in days
            if d.weekday() < 5 and d >= date(2023, 11, 14)
            for i in range(6)
        )

    return page


def test_a_deep_pull_stopped_part_way_goes_on_where_it_stopped_and_asks_no_page_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    live, asked = tmp_path / bars.LIVE, list[date]()
    monkeypatch.setattr(history, "page", pretend(asked))
    args = (live, [AAPL], {"AAPL": 1}, "5m", 2024, SAT, lambda _: None)
    assert deep(*args, pages=2)[0].endswith("stopped at its page limit") and len(asked) == 2
    assert "done" in deep(*args)[0] and len(set(asked)) == len(asked) > 30  # none asked twice
    fives = bars.five(live, AAPL, EPOCH, SAT)
    days = {b.start.date() for b in fives}
    assert min(days) <= date(2024, 1, 1) and len(fives) == 6 * len(days)  # each day once
    assert days == {d for d in map(date.fromordinal, range(min(days).toordinal(), SAT.toordinal()))
                    if d.weekday() < 5}  # fmt: skip
    for frame, per_day in (("15m", 2), ("30m", 1)):
        open_days = venues.sessions(AAPL.venue, min(days), SAT.date())  # no rolled bar on a holiday
        assert len(bars.timed(live, AAPL, frame, EPOCH, SAT)) == per_day * len(open_days)


def test_a_silent_page_is_named_and_the_next_line_still_goes_and_a_round_is_never_asked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    live, asked = tmp_path / bars.LIVE, list[date]()
    monkeypatch.setattr(history, "page", pretend(asked, silent="AAPL"))
    told = deep(live, [AAPL, NVDA], {"AAPL": 1, "NVDA": 1}, "5m", 2026, SAT, lambda _: None)
    assert "AAPL 5m: the page before 2026-11-14 unheard" in told[0] and "NVDA" in told[1] and asked
    monkeypatch.undo()
    monkeypatch.setattr(paper, "dial", lambda *_: pytest.fail("a page was asked in a round"))
    first = datetime.combine(date(2026, 11, 16), conformance_tape.ROUNDS[0][0], UTC)
    told = deep(
        live, [AAPL], {"AAPL": 1}, "5m", 2024, first + timedelta(minutes=10), lambda _: None
    )
    assert "desk round" in told[0] and len(told) == 1


def test_a_pass_whose_only_red_cells_all_rest_for_the_day_asks_nothing_and_ends_clean_naming_them(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    both = {line.symbol: listing.Listing(line, "1", "SMART", 1, STEP) for line in POLLED_LINES}
    monkeypatch.setattr(listing, "kept", lambda *_: both)
    sent: list[list[tuple[Line, str]]] = []

    def run(asks: list[tuple[Line, str]], *_: Any, **__: Any) -> int:
        sent.append(asks)
        return len(asks)

    monkeypatch.setattr(history, "run", run)
    now = datetime(2026, 11, 14, 12, tzinfo=UTC)
    day = Bar(date(2026, 11, 12), PRICE, PRICE, PRICE, PRICE, 7)
    for line in POLLED_LINES:  # the dailies are held: only the intraday cells are red
        keeper(tmp_path / bars.LIVE, {line.symbol: 1})(line, "1d", (day,))
    cells = [(line, f) for line in POLLED_LINES for f in history.PULLED if f != "1d"]
    for line, frame in cells[1:]:
        backfill.keep_cell_empty(
            tmp_path / bars.LIVE, line, frame, backfill.PULL_SOURCES, now.date()
        )
    assert main(tmp_path, now, []) == 0  # one cell is due: asked, as before
    assert sent == [[cells[0]]]
    assert f"{len(cells) - 1} cells rest today" in capsys.readouterr().out
    backfill.keep_cell_empty(tmp_path / bars.LIVE, *cells[0], backfill.PULL_SOURCES, now.date())
    assert main(tmp_path, now, []) == 0  # every cell rests: no ask, a clean end naming them
    assert sent == [[cells[0]]]
    out = capsys.readouterr()
    assert out.out.startswith(f"0 asks made, 0 to go, 0 rolled; {len(cells)} cells rest today")
    assert f"{cells[0][0].symbol}/{cells[0][1]}" in out.out


def test_a_greenkeeper_pass_walks_each_polled_lines_minutes_back_from_its_oldest_bar_and_never_asks_a_page_twice(  # noqa: E501 (the named check's own name)
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    live, asked = tmp_path / bars.LIVE, list[tuple[str, date]]()
    third = next(x for x in POLLED_LINES if x not in (AAPL, NVDA))
    units, noted = {x.symbol: 1 for x in (AAPL, NVDA, third)}, list[date]()
    broker = pretend(noted)

    def page(line: Line, frame: str, end: date, *_: Any) -> Any:
        asked.append((line.symbol, end))
        return broker(line, frame, end)

    monkeypatch.setattr(history, "page", page)
    deep(live, [AAPL], units, "5m", 2000, SAT, lambda _: None)  # AAPL walked: the broker ran out
    deep(live, [NVDA], units, "5m", 2024, SAT, lambda _: None, pages=2)  # NVDA part-walked
    oldest, before = bars.oldest(live, NVDA, "5m"), len(asked)
    assert oldest is not None
    told = deep_pass(live, [AAPL, NVDA, third], units, ("5m",), SAT, lambda _: None, pages=2)
    assert asked[before:] == [("NVDA", oldest.date() + timedelta(1)), (third.symbol, SAT.date())]
    assert "AAPL 5m: the broker had nothing older today, done" in told[0] and len(told) == 3
    assert len(set(asked)) == len(asked)  # no page asked twice, in all the passes
    morrow = deep(live, [AAPL], units, "5m", 2000, SAT + timedelta(1), lambda _: None)
    assert "nothing older, done" in morrow[0] and len(asked) > before + 2  # asked again next day


def test_a_greenkeeper_pass_asks_every_line_a_page_when_the_broker_answers_at_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The deep pass is bounded by the broker's pacing and its own time, not a page count."""
    lines, asked = list(POLLED_LINES[:6]), list[str]()

    def page(line: Line, *_: Any) -> Any:
        asked.append(line.symbol)
        return ()

    monkeypatch.setattr(history, "page", page)
    units = {x.symbol: 1 for x in lines}
    deep_pass(tmp_path / bars.LIVE, lines, units, ("5m",), SAT, lambda _: None)
    assert sorted(asked) == sorted(x.symbol for x in lines)


def test_a_greenkeeper_pass_that_runs_into_a_desk_round_asks_no_page_in_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each deep page is asked at the pass's true moment: the first one due inside a desk
    round is not sent, the pass ends there in the reader's own words."""
    lines, asked, gone = list(POLLED_LINES[:6]), list[str](), [0.0]

    def page(line: Line, _: str, __: date, at: datetime, *___: Any) -> Any:
        if not history.quiet(at):
            raise history.Busy(history._busy())
        asked.append(line.symbol)
        gone[0] += 180.0  # three minutes a page
        return ()

    monkeypatch.setattr(history, "page", page)
    units = {x.symbol: 1 for x in lines}
    began = datetime(2026, 11, 16, 14, 25, tzinfo=UTC)
    told = deep_pass(
        tmp_path / bars.LIVE, lines, units, ("5m",), began, lambda _: None, clock=lambda: gone[0]
    )
    assert asked == [x.symbol for x in lines[:2]]
    assert told[-1] == history._busy()


@pytest.fixture(autouse=True)
def _no_deep_page(monkeypatch: pytest.MonkeyPatch) -> None:
    """The pass's deep pages dial no gateway here: the broker answers every page empty."""
    monkeypatch.setattr(history, "page", lambda *_: ())


def test_a_london_price_is_turned_by_the_listing_the_history_job_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The unit the history job learns of a London line is kept where the collector's one
    reader looks, so a vendor's close in pence is kept in pounds and never refused."""
    sgln = next(line for line in LINES if line.symbol == "SGLN")

    def read(lines: Iterable[Line], *_: Any, **__: Any) -> dict[str, Any]:
        return {
            x.symbol: listing.Listing(x, "1", "LSEETF", 100, STEP)
            if x == sgln
            else listing.Unlisted(x, "not listed in this test")
            for x in lines
        }

    def run(asks: Any, keep: Any, *_: Any, **__: Any) -> int:
        told = Decimal(5534)
        for line, frame in asks:
            if frame == "1d":
                keep(line, frame, (Bar(date(2026, 11, 13), told, told, told, told, 7),))
        return len(asks)

    def refuse(*_: Any, **__: Any) -> None:
        raise ConnectionRefusedError("nothing listens at 4002")

    monkeypatch.setattr(listing, "read", read)
    monkeypatch.setattr(history, "run", run)
    monkeypatch.setattr(socket, "create_connection", refuse)
    now = datetime(2026, 11, 14, 12, tzinfo=UTC)
    assert main(tmp_path, now, []) == 0
    day = str(now.date())
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as store:
        for statement in collector.SCHEMA:
            store.execute(statement)
        store.execute(
            "INSERT INTO fact VALUES (?, ?, ?, ?, ?)",
            (collector.PRICE, "eodhd", "SGLN", day, "5534"),
        )
        store.commit()
    assert collector.prices(tmp_path, now.date()) == (
        [collector.Price("SGLN", "eodhd", day, "5534", 100, Decimal("55.34"))],
        [],
    )


def test_a_greenkeeper_pass_opens_a_write_round_only_for_bars_it_lands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A pass over 55 lines opened 990 write rounds, 18 a line, nearly all landing nothing:
    each round commits both databases, so most of a pass's time was empty commits."""
    live = tmp_path / bars.LIVE
    lines = [line for line in LINES if line.symbol in ("VUAG", "ISF")]
    days = tuple(Bar(date(2026, 11, d), PRICE, PRICE, PRICE, PRICE, 5) for d in range(16, 21))
    for line in lines:
        keeper(live, {line.symbol: 1})(line, "1d", days)
    opened, writing = list[bars.Source](), bars.writing

    @contextmanager
    def counted(path: Path, source: bars.Source = bars.Source.ARCHIVE) -> Iterator[Any]:
        opened.append(source)
        with writing(path, source) as round_:
            yield round_

    monkeypatch.setattr(bars, "writing", counted)
    assert green(live, lines, datetime(2026, 11, 20, 18, tzinfo=UTC)) == (2, [])
    assert opened == [bars.Source.ROLLUP_1D] * 2


LINE = next(line for line in LINES if line.symbol == "VUAG")
PRICE = Decimal("110.5")


def test_a_pulled_five_or_thirty_minute_bar_in_pence_among_pounds_never_lands_and_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """26 Dec (RB-703): a pulled day in pence is refused at the writer, but the broker's five and
    thirty minute bars land unjudged: a bar a hundredfold off the line's held bars is not kept."""
    live, keep = tmp_path / bars.LIVE, keeper(tmp_path / bars.LIVE, {"VUAG": 1})
    start, end = datetime(2026, 11, 12, 9, 30, tzinfo=UTC), datetime(2026, 11, 13, tzinfo=UTC)
    big = PRICE * 100
    for frame, step in (("5m", 5), ("30m", 30)):
        at = [start + timedelta(minutes=step * k) for k in range(4)]
        pounds = tuple(Candle(t, PRICE, PRICE, PRICE, PRICE, 3, "ibkr") for t in at[:3])
        assert keep(LINE, frame, pounds) == 3
        assert keep(LINE, frame, (Candle(at[3], big, big, big, big, 3, "ibkr"),)) == 0, frame
        held = (
            bars.five(live, LINE, start, end)
            if frame == "5m"
            else bars.timed(live, LINE, frame, start, end)
        )
        assert [b.close for b in held] == [PRICE] * 3, frame
        told = capsys.readouterr().err
        assert "VUAG" in told and f"{at[3]:%Y-%m-%d %H:%M}" in told, told


def test_one_roll_builds_hourly_bars_from_the_half_hours_it_rolls_from_five_minute_bars(
    tmp_path: Path,
) -> None:
    """A line held only in five-minute bars gets its hours in that one roll."""
    line = next(x for x in LINES if x.symbol == "VUAG")
    price = Decimal("110.5")
    live, keep = tmp_path / bars.LIVE, keeper(tmp_path / bars.LIVE, {"VUAG": 1})
    open_ = datetime(2026, 11, 12, 8, 0, tzinfo=UTC)  # a London session, 08:00 to 16:30
    fives = tuple(
        Candle(open_ + timedelta(minutes=5 * n), price, price, price, price, 1, "ibkr")
        for n in range(102)
    )
    keep(line, "5m", fives)
    end = open_ + timedelta(days=1)
    assert roll(live, line, end) == 34 + 17 + 9 + 3  # quarter, half, whole and four hours
    assert len(bars.timed(live, line, "1h", EPOCH, end)) == 9
    assert len(bars.timed(live, line, "4h", EPOCH, end)) == 3
    assert roll(live, line, end) == 0  # a second roll adds nothing


def _job(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    share: float,
) -> tuple[list[str], str]:  # fmt: skip
    """The job run with a pull and a roll-up each spending `share` of its pass: pages, words."""
    lines, now, asked = POLLED_LINES[:6], [0.0], list[str]()
    sat, step = datetime(2026, 11, 14, 12, tzinfo=UTC), ((Decimal(0), Decimal("0.01")),)
    fake = SimpleNamespace(monotonic=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s))
    monkeypatch.setattr(history_write, "clocks", fake)

    def read(wanted: Iterable[Line], *_: Any, **__: Any) -> dict[str, Any]:
        return {x.symbol: listing.Listing(x, "1", "SMART", 1, step) for x in wanted if x in lines}

    def spend(*_: Any, **__: Any) -> Any:
        now[0] += history_write.PASS_SECONDS * share
        return 0

    def green_(*_: Any, **__: Any) -> tuple[int, list[str]]:
        spend()
        return 0, []

    def page(line: Line, *_: Any) -> Any:
        asked.append(line.symbol)
        return ()

    monkeypatch.setattr(listing, "read", read)
    monkeypatch.setattr(history, "run", spend)
    monkeypatch.setattr(history_write, "green", green_)
    monkeypatch.setattr(history, "page", page)
    assert main(tmp_path, sat, []) == 0
    told = capsys.readouterr()
    return asked, told.out + told.err


def test_the_greenkeeper_job_asks_no_deep_page_once_its_one_deadline_is_spent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A pull and a roll-up that together spend the job's one deadline leave the deep pages
    unasked and named; with time left (the control) the pages are asked."""
    asked, words = _job(tmp_path, monkeypatch, capsys, 0.6)
    assert asked == [] and "not reached" in words
    asked, words = _job(tmp_path, monkeypatch, capsys, 0.1)
    assert asked and "not reached" not in words


def test_the_greenkeepers_deep_pages_ask_nothing_past_the_jobs_one_deadline_and_name_the_lines_left(  # noqa: E501 (the named check's own name)
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Past the job's one deadline no deep page is asked; each line left is named as not reached."""
    lines, asked, gone = list(POLLED_LINES[:6]), list[str](), [0.0]

    def page(line: Line, *_: Any) -> Any:
        asked.append(line.symbol)
        gone[0] += 180.0  # three minutes a page
        return ()

    monkeypatch.setattr(history, "page", page)
    units = {x.symbol: 1 for x in lines}
    sat = datetime(2026, 11, 14, 12, tzinfo=UTC)
    told = deep_pass(
        tmp_path / bars.LIVE, lines, units, ("5m",), sat, lambda _: None,
        clock=lambda: gone[0], ends=400.0,
    )  # fmt: skip
    assert asked == [x.symbol for x in lines[:3]]
    assert told[3:] == [f"not reached: {x.symbol} 5m" for x in lines[3:]]


def test_deep_pages_ask_at_most_thirty_in_ten_minutes_while_a_market_is_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-700: by day the crash watch keeps half of the broker's sixty questions in ten minutes."""
    lines, gone, asked = list(POLLED_LINES[:50]), [0.0], list[float]()

    def page(*_: Any) -> Any:
        asked.append(gone[0])
        gone[0] += 1.0  # a page a second, were nothing to hold it
        return ()

    def wait(seconds: float) -> None:
        gone[0] += seconds

    monkeypatch.setattr(history, "page", page)
    units = {x.symbol: 1 for x in lines}

    def run(name: str, day: int, ends: float | None = None) -> list[str]:
        asked.clear()
        gone[0], at = 0.0, datetime(2026, 11, day, 10, tzinfo=UTC)
        return deep_pass(
            tmp_path / name, lines, units, ("5m",), at, wait, clock=lambda: gone[0], ends=ends
        )

    run("day.db", 16)  # a Monday morning, London open
    assert len(asked) == len(lines)
    assert max(sum(0 <= b - a < 600 for b in asked) for a in asked) <= 30
    run("shut.db", 14)  # a Saturday, every market shut: no pause
    assert len(asked) == len(lines) and gone[0] == len(lines)
    told = run("late.db", 16, 100.0)  # a wait past the deadline is not sat out: the rest named
    assert len(asked) == 30 and gone[0] == 30
    assert told[30:] == [f"not reached: {x.symbol} 5m" for x in lines[30:]]


def test_the_greenkeepers_first_asks_stop_at_the_jobs_one_deadline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Past the deadline no ask is made; with time left all are; the job hands run its deadline."""
    asks, gone, made = [(x, "1d") for x in POLLED_LINES[:4]], [0.0], list[str]()

    def fetch(line: Any, _frame: str) -> Any:
        gone[0] += 100.0
        made.append(line.symbol)
        return ()

    n = history.pull(
        asks, fetch, lambda *_: None, None, lambda: True, ends=150.0, clock=lambda: gone[0]
    )
    assert n == 2 and made == [x.symbol for x, _ in asks[:2]]
    gone[0], made[:] = 0.0, []
    assert (
        history.pull(
            asks, fetch, lambda *_: None, None, lambda: True, ends=1e9, clock=lambda: gone[0]
        )
        == 4
    )

    both = {x.symbol: listing.Listing(x, "1", "SMART", 1, STEP) for x in POLLED_LINES}
    monkeypatch.setattr(listing, "kept", lambda *_: both)
    day = Bar(date(2026, 11, 12), PRICE, PRICE, PRICE, PRICE, 7)
    for x in POLLED_LINES:
        keeper(tmp_path / bars.LIVE, {x.symbol: 1})(x, "1d", (day,))
    seen: dict[str, Any] = {}

    def run(*_: Any, **kw: Any) -> int:
        seen.update(kw)
        return 0

    monkeypatch.setattr(history, "run", run)
    monkeypatch.setattr(history_write, "green", lambda *_: (0, []))
    monkeypatch.setattr(history_write, "deep_pass", lambda *_, **__: [])
    assert main(tmp_path, datetime(2026, 11, 14, 12, tzinfo=UTC), []) == 0
    assert seen["clock"] is clocks.monotonic and seen["ends"] > 0
