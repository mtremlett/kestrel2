"""keeper_live: a line with no one-minute history yet is started from IBKR, not a failure."""

import io
import socket
import sqlite3
import threading
import time
from collections.abc import Callable, Sequence
from contextlib import closing
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, BinaryIO

import pytest

from desk import bars, keeper, keeper_live, listing, live, paper
from desk.bars import Five, Source
from desk.lines import POLLED_LINES, TRADED, Line
from desk.listing import Listing, Unlisted
from desk.spans import Timed
from desk.store import Refused


def test_a_line_with_no_one_minute_history_is_started_and_the_job_is_clean(tmp_path: Path) -> None:
    hot, line = tmp_path / keeper.HOT, Line("EQQQ", "LSE", "GBP", 1)
    now = datetime(2026, 11, 17, 10, tzinfo=bars.EPOCH.tzinfo)
    price = Decimal(5)

    def ask(one: Line, when: datetime) -> tuple[Timed, ...]:
        bars.timed(hot, one, "1m", when - timedelta(hours=1), when)  # as live.minutes reads it
        return (Timed("1m", when - timedelta(minutes=1), price, price, price, price, 1),)

    words, stale = keeper_live.minute_round(hot, (line,) * 2, now, ask)
    assert stale == [] and words.startswith("live: ")
    assert len(bars.timed(hot, line, "1m", now - timedelta(hours=1), now)) == 1


def test_a_polled_round_counts_its_requests_and_a_pacing_refusal_halves_the_rate(
    tmp_path: Path,
) -> None:
    hot, now = tmp_path / keeper.HOT, datetime(2026, 11, 17, 10, tzinfo=bars.EPOCH.tzinfo)
    lines = [Line(f"S{k}", "LSE", "GBP", 1) for k in range(40)]
    asked: list[str] = []

    def ask(one: Line, when: datetime) -> tuple[Timed, ...]:
        asked.append(one.symbol)
        if one.symbol == "S1":
            raise ValueError("pacing violation")
        return (
            Timed(
                "1m", when - timedelta(minutes=1), Decimal(5), Decimal(5), Decimal(5), Decimal(5), 1
            ),
        )

    words, requests, refusals = keeper_live.polled_round(
        hot, lines, now, ask, 5, 27, keeper.SETTLED
    )
    assert (requests, refusals, len(asked)) == (27, 1, 27) and "1 pacing refusals" in words
    assert (
        keeper.pace(5, 27, refusals) == keeper.POLLED[5][0] and keeper.pace(5, 200, refusals) == 100
    )


def test_a_polled_round_whose_lines_answer_slowly_asks_them_side_by_side_by_the_count_never_the_clock(  # noqa: E501 - the box's named check
    tmp_path: Path,
) -> None:
    """Every history question took 30 s on 11 Dec and 38 polled lines asked one by one outran the
    runner's 1800 s: the lines ask side by side, one id each; a refused line leaves the rest. The
    proof counts asks in flight: each ask holds until every client is in flight."""
    hot, now = tmp_path / keeper.HOT, datetime(2026, 11, 17, 10, tzinfo=bars.EPOCH.tzinfo)
    lines = [Line(f"S{k:02d}", "LSE", "GBP", 1) for k in range(38)]
    width, lock, all_in = len(live.POLLED_CLIENTS[5]), threading.Lock(), threading.Event()
    flight = [0, 0]  # asks in flight now, the most at once

    def ask(_one: Line, when: datetime) -> tuple[Timed, ...]:
        with lock:
            flight[0] += 1
            flight[1] = max(flight)
            if flight[0] == width:
                all_in.set()
        assert all_in.wait(30), "the asks did not overlap"
        with lock:
            flight[0] -= 1
        price = Decimal(5)
        return (Timed("1m", when - timedelta(minutes=1), price, price, price, price, 1),)

    _, requests, _ = keeper_live.polled_round(hot, lines, now, ask, 5, 38, keeper.SETTLED)
    assert (flight[1], requests) == (width, 38)


def test_a_polled_round_whose_lines_answer_slowly_ends_within_one_wait_per_client_and_keeps_every_line(  # noqa: E501 - the box's named check
    tmp_path: Path,
) -> None:
    """A refused line is named stale and leaves the other 37 kept, with no stopwatch."""
    hot, now = tmp_path / keeper.HOT, datetime(2026, 11, 17, 10, tzinfo=bars.EPOCH.tzinfo)
    lines = [Line(f"S{k:02d}", "LSE", "GBP", 1) for k in range(38)]

    def ask(one: Line, when: datetime) -> tuple[Timed, ...]:
        if one.symbol == "S07":
            raise ValueError("no data farm")
        price = Decimal(5)
        return (Timed("1m", when - timedelta(minutes=1), price, price, price, price, 1),)

    words, requests, _ = keeper_live.polled_round(hot, lines, now, ask, 5, 38, keeper.SETTLED)
    assert requests == 38 and "1 stale" in words
    for line in lines:
        held = bars.timed(hot, line, "1m", now - timedelta(hours=1), now)
        assert len(held) == (line.symbol != "S07")


class Held:
    """One line that never answers, and the wait a round is handed in place of the wall clock: it
    returns once the held line is asked and every other worker is done, noting the limit told."""

    def __init__(self, symbol: str) -> None:
        self.symbol, self.release, self.reached = symbol, threading.Event(), threading.Event()
        self.threads: list[threading.Thread] = []
        self.told: list[float | None] = []

    def hold(self, line: Line) -> None:
        """Called by the ask: the held line parks until the test ends."""
        if line.symbol == self.symbol:
            self.threads.append(threading.current_thread())
            self.reached.set()
            self.release.wait(30)

    def wait(self, workers: Sequence[threading.Thread], seconds: float | None) -> None:
        """The handed wait: no stopwatch, only the other lines' answers."""
        self.told.append(seconds)
        assert self.reached.wait(30), "the held line was never asked"
        for worker in workers:
            if worker not in self.threads:
                worker.join(30)


def test_the_wall_wait_returns_at_its_limit_leaving_a_worker_that_never_answers() -> None:
    """The default wait production runs: it joins only up to `seconds` and leaves the worker
    running (a daemon), so a request that never answers cannot hold a round past its limit."""
    release = threading.Event()
    worker = threading.Thread(target=lambda: release.wait(30), daemon=True)
    worker.start()
    keeper_live.wall([worker], 0.05)
    assert worker.is_alive()
    release.set()
    worker.join(30)


def test_a_rounds_deadline_is_the_wait_it_is_handed_never_the_wall() -> None:
    """red record: the deadline tests raced a 0.3 s wall clock on a busy PC. `_answered` waits as
    it is handed, is told its limit, and names the unanswered line with the others kept."""
    now, held = datetime(2026, 11, 17, 10, tzinfo=UTC), Held("B")
    lines = [Line(s, "LSE", "GBP", 1) for s in "AB"]

    def ask(line: Line, _when: datetime) -> tuple[Timed, ...]:
        held.hold(line)
        return ()

    got = keeper_live._answered(lines, now, ask, 2, 7.0, held.wait)
    held.release.set()
    assert got[lines[0]] == () and got[lines[1]] == Refused(f"{keeper_live.UNANSWERED} 7.0 s")
    assert held.told == [7.0]


def test_a_polled_round_whose_line_answers_past_its_deadline_ends_in_time_naming_it_and_keeps_the_others(  # noqa: E501 - the box's named check
    tmp_path: Path,
) -> None:
    """red record job-keeper-polled-5: an answer nothing limited ran past the runner's 1800 s and
    killed the round: it waits only POLLED_ROUND_SECONDS and counts the unanswered line stale."""
    now, hot, held = datetime(2026, 11, 17, 10, tzinfo=UTC), tmp_path / keeper.HOT, Held("P0")
    lines = [Line(f"P{k}", "LSE", "GBP", 1) for k in range(3)]

    def ask(line: Line, _when: datetime) -> tuple[Timed, ...]:
        held.hold(line)
        price = Decimal(5)
        return (Timed("1m", now - timedelta(minutes=1), price, price, price, price, 1),)

    words, requests, _ = keeper_live.polled_round(
        hot, lines, now, ask, 5, 3, keeper.SETTLED, held.wait
    )
    held.release.set()
    assert held.told == [keeper_live.POLLED_ROUND_SECONDS] and requests == 3 and "1 stale" in words
    for line in lines[1:]:
        assert len(bars.timed(hot, line, "1m", now - timedelta(hours=1), now)) == 1


def test_a_polled_round_after_a_close_asks_the_shut_venues_lines_within_the_settle_time(
    tmp_path: Path,
) -> None:
    hot, lines = tmp_path / keeper.HOT, [Line(f"S{k}", "LSE", "GBP", 1) for k in range(3)]
    close = datetime(2026, 12, 10, 16, 30, tzinfo=bars.EPOCH.tzinfo)
    asked: list[str] = []

    def ask(one: Line, _: datetime) -> tuple[Timed, ...]:
        asked.append(one.symbol)
        return ()

    for later, wanted in ((5, 3), (60, 0)):
        asked.clear()
        keeper_live.polled_round(
            hot, lines, close + timedelta(minutes=later), ask, 5, 3, keeper.SETTLED
        )
        assert len(asked) == wanted


def test_a_line_the_broker_has_no_definition_for_is_untradeable_not_a_miss(tmp_path: Path) -> None:
    hot, now = tmp_path / keeper.HOT, datetime(2026, 11, 17, 10, tzinfo=bars.EPOCH.tzinfo)
    line = Line("IDTL", "LSE", "USD", 1)

    def ask(one: Line, _: datetime) -> tuple[Timed, ...]:
        raise live.Untradeable(f"no IBKR real-time data on paper for {one.symbol}: no definition")

    words, stale = keeper_live.minute_round(hot, (line,) * 2, now, ask)
    assert stale == [] and "untradeable: IDTL" in words


def test_a_roll_beside_a_second_writer_ends_inside_its_budget_or_names_the_holder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A writer holding the hot database's lock never holds the roll: it reads the hot week as
    its WAL snapshot and ends at once with the bars copied (17 rounds hung on 4 Dec)."""
    hot, now, price = tmp_path / keeper.HOT, datetime(2026, 11, 16, 10, tzinfo=UTC), Decimal(5)
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(Line("BBB", "LSE", "GBP", 1), (Five(now, price, price, price, price, 1),))
    with closing(sqlite3.connect(hot, timeout=0)) as second:
        second.execute("BEGIN IMMEDIATE")  # a second writer in flight on the hot database
        monkeypatch.setattr(bars, "WAIT", 0.0)  # no wait for a lock: a roll needing one fails
        assert keeper_live.roll(hot).startswith("roll: 1 bars")
        second.rollback()


def test_ninety_streamed_lines_build_minute_bars_and_a_pacing_refusal_halves_the_ramp(
    tmp_path: Path,
) -> None:
    """Of 95 lines in session the first STREAMS (90) are streamed, the five left counted; each
    one's trades build its ended one-minute bars; the forming minute's trades are asked again the
    next round from the newest kept bar's end, never lost; a trade out of session (in the
    evening's auction and before the open, from the first ask's EPOCH) is never kept as a bar;
    New York's last minute, with no auction to wait in, is kept STRAGGLE after its close."""
    hot, now = tmp_path / keeper.HOT, datetime(2026, 11, 17, 10, 2, 30, tzinfo=UTC)
    lines = [Line(f"S{k}", "LSE", "GBP", 1) for k in range(95)]
    at, asked = now.replace(second=0) - timedelta(minutes=2), []
    trades = [(-62880, 99), (-7230, 99), (20, 7), (0, 5), (40, 4), (60, 6), (130, 9)]  # 10:02 forms

    def stream(one: Line, since: datetime) -> tuple[keeper_live.Quote, ...]:
        asked.append((one.symbol, since))
        if one.symbol == "S1":
            raise ValueError("420 pacing violation")
        tape = ((at + timedelta(seconds=s), Decimal(p), 10) for s, p in trades)
        return tuple(quote for quote in tape if quote[0] >= since)

    words, streams, refusals = keeper_live.streamed_round(hot, lines, now, stream)
    assert (streams, refusals, len(asked)) == (90, 1, 90) and "1 pacing refusals" in words
    assert "5 in session not streamed" in words
    trades += [(170, 11), (190, 3)]  # the stream's next trades: 10:02:50, and 10:03:10 forming
    keeper_live.streamed_round(hot, lines, now + timedelta(minutes=1), stream)
    kept = bars.timed(hot, lines[0], "1m", at - timedelta(days=1), now + timedelta(minutes=1))
    assert asked[90] == ("S0", at + timedelta(minutes=2))
    assert [(int(b.open), int(b.high), int(b.low), int(b.close), b.volume) for b in kept] == [
        (5, 7, 4, 4, 30),
        (6, 6, 6, 6, 10),
        (9, 11, 9, 11, 20),
    ]
    assert keeper.pace(5, 200, refusals) == 100
    us, close = Line("US1", "US", "USD", 1), datetime(2026, 11, 17, 21, tzinfo=UTC)
    trades[:] = [(39570, 40)]  # 20:59:30, New York's last minute
    for wait, held in ((keeper_live.STRAGGLE - timedelta(seconds=1), 0), (keeper_live.STRAGGLE, 1)):
        keeper_live.streamed_round(hot, [us], close + wait, stream)
        assert len(bars.timed(hot, us, "1m", close - timedelta(hours=1), close)) == held


def test_the_roll_copies_from_the_oldest_day_the_long_database_lacks(tmp_path: Path) -> None:
    """#3602 dropped two bars: one written 59 days back after the last roll (the daily audit) and
    a filled recent hole. The days the long database lacks are the days the writer marked since the
    last roll; `--roll` copies from the oldest of them, never from 1970: both bars reach the long
    database, and a day untouched since the last roll is never read again."""
    hot, now, price = tmp_path / keeper.HOT, datetime(2026, 11, 16, 10, tzinfo=UTC), Decimal(5)
    line, long = Line("BBB", "LSE", "GBP", 1), bars.files(tmp_path / keeper.HOT)[bars.DAILY]
    hole, back, step = now - timedelta(days=1), now - timedelta(days=59), timedelta(minutes=5)
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(line, [Five(at, price, price, price, price, 1) for at in (now, hole + step)])
    assert keeper_live.roll(hot).startswith("roll: 2 bars")
    with closing(sqlite3.connect(long)) as gone, gone:  # the long one loses an untouched day's bar
        gone.execute("DELETE FROM bar WHERE at = ?", (bars._seconds(now),))
    with bars.writing(hot, Source.BACKFILL) as kept:  # the hole filled, the audit's old bar
        kept.five(line, [Five(at, price, price, price, price, 1) for at in (hole, back)])
    assert keeper_live.roll(hot).startswith("roll: 2 bars")
    held = [b.start for b in bars.five(long, line, back, now + timedelta(1))]
    assert held == [back, hole, hole + step]  # `now`'s day was never read again
    assert keeper_live.roll(hot).startswith("roll: 0 bars")
    hot.unlink()  # the short database made again, the long one's stamps kept: none is met again
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(line, [Five(now, price, price, price, price, 1)])
    assert keeper_live.roll(hot).startswith("roll: 1 bars")
    with closing(sqlite3.connect(hot)) as old, old:  # a short database made before its marks
        old.execute("DROP TABLE changed")
    with closing(sqlite3.connect(long)) as gone, gone:  # and a long one made before them
        gone.execute("DELETE FROM bar WHERE at = ?", (bars._seconds(now),))
        gone.execute("DROP TABLE rolled")
    assert keeper_live.roll(hot).startswith("roll: 1 bars")  # each day it holds marked once


def test_a_resident_stream_keeps_each_us_lines_ended_minutes_on_its_own_client_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A fake door streams trades for two US lines: each ended minute is kept as a one-minute
    bar, the forming one is not, and the stream starts and asks as its own client id."""
    told = ["176|20261117 15:00:00 GMT", "9|1|7", "15|1|DU0000001"]
    for number, cost, second in ((1, "10", 10), (2, "20", 20), (1, "11", 65)):
        stamp = 1794927600 + second  # 2026-11-17 15:00:00 UTC
        told.append(f"46|1|{number}|48|{cost};5;{stamp}000;9;1.0;true")
    wire = io.BytesIO(b"".join(paper.message(*m.split("|")) for m in told))
    sent: list[bytes] = []

    def dial(talk: Callable[[BinaryIO, paper.Send], int], seconds: float) -> int:
        assert seconds == live.QUIET  # a quiet gateway ends a step's wait, never the stream
        return talk(wire, sent.append)

    monkeypatch.setattr(paper, "dial", dial)
    start = datetime(2026, 11, 17, 15, 0, 30, tzinfo=UTC)
    times = iter(start + timedelta(seconds=20 * k) for k in range(9))
    us = [line for line in TRADED if line.venue == "US"][:2]
    found = {
        ln: Listing(ln, str(n), "SMART", 1, ((Decimal(0), Decimal("0.01")),))
        for n, ln in enumerate(us, 1)
    }
    hot = tmp_path / keeper.HOT
    rounds, refused = keeper_live.hold(
        hot, found, lambda: next(times), lambda t: t >= start + timedelta(seconds=80)
    )
    assert (rounds, refused) == (1, [])
    assert paper.message(paper.START, 2, live.STREAM_CLIENT, "") in b"".join(sent)
    others = [paper.DESK, paper.ZOO_CLIENT, live.CLIENT, *sum(live.POLLED_CLIENTS.values(), ())]
    assert live.STREAM_CLIENT not in others
    for line, price in zip(us, (10, 20), strict=True):
        kept = bars.timed(hot, line, "1m", start - timedelta(hours=1), start + timedelta(hours=1))
        assert [(b.start.minute, int(b.close)) for b in kept] == [(0, price)]


def test_a_minute_the_locked_store_refuses_is_named_and_the_stream_keeps_its_trades_for_the_next(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """red record job-keeper-stream-2026-12-11: the store was locked for one minute of three. The
    stream runs on, the refused minute is named with its holder, and its bar is kept at the next."""
    stamp = 1794927600  # 2026-11-17 15:00:00 UTC
    told = ["176|20261117 15:00:00 GMT", "9|1|7", "15|1|DU0000001"]
    told += [f"46|1|1|48|10;5;{(stamp + s) * 1000};9;1.0;true" for s in (10, 65, 125, 185)]
    wire = io.BytesIO(b"".join(paper.message(*m.split("|")) for m in told))
    monkeypatch.setattr(paper, "dial", lambda talk, **_: talk(wire, lambda _: None))
    real, calls = keeper_live.streamed_round, []

    def locked_once(*args: Any) -> tuple[str, int, int]:
        calls.append(args[2])
        if len(calls) == 1:
            raise bars.NoRound("no round begun: database is locked; held by: pid 4242")
        return real(*args)

    monkeypatch.setattr(keeper_live, "streamed_round", locked_once)
    start = datetime(2026, 11, 17, 15, 0, 30, tzinfo=UTC)
    times = iter(start + timedelta(seconds=40 * k) for k in range(9))
    line = next(ln for ln in TRADED if ln.venue == "US")
    found = {line: Listing(line, "1", "SMART", 1, ((Decimal(0), Decimal("0.01")),))}
    hot = tmp_path / keeper.HOT
    rounds, refused = keeper_live.hold(
        hot, found, lambda: next(times), lambda t: t >= start + timedelta(seconds=180)
    )
    assert (rounds, len(calls), len(refused)) == (2, 3, 1)
    assert refused[0].startswith("15:01 ") and "held by: pid 4242" in refused[0]
    kept = bars.timed(hot, line, "1m", start - timedelta(hours=1), start + timedelta(hours=1))
    assert [b.start.minute for b in kept] == [0, 1, 2]  # the refused minute's bar came at the next


def test_a_stream_the_gateway_tells_a_farm_broke_asks_again_and_keeps_the_trades_it_held(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """red record job-keeper-stream-red3-2566056124: 2157 mid-session ended the stream. Now the
    minutes before and after the news are kept, and the line is stopped and asked once more."""
    stamp = 1794927600  # 2026-11-17 15:00:00 UTC
    trade = "46|1|1|48|10;5;{};9;1.0;true"
    told = ["176|20261117 15:00:00 GMT", "9|1|7", "15|1|DU0000001"]
    told += [trade.format((stamp + 10) * 1000), "4|2|-1|2157|Sec-def data farm is broken:secdefeu"]
    told += [trade.format((stamp + s) * 1000) for s in (65, 66, 67)]
    wire = io.BytesIO(b"".join(paper.message(*m.split("|")) for m in told))
    sent: list[bytes] = []
    monkeypatch.setattr(paper, "dial", lambda talk, **_: talk(wire, sent.append))
    start = datetime(2026, 11, 17, 15, 0, 30, tzinfo=UTC)
    times = iter(start + timedelta(seconds=20 * k) for k in range(12))
    line = next(ln for ln in TRADED if ln.venue == "US")
    found = {line: Listing(line, "1", "SMART", 1, ((Decimal(0), Decimal("0.01")),))}
    hot = tmp_path / keeper.HOT
    rounds, refused = keeper_live.hold(
        hot, found, lambda: next(times), lambda t: t >= start + timedelta(seconds=110)
    )
    assert (rounds, refused) == (2, [])
    asks = [m for m in sent if m[4:].startswith(f"{paper.ASK_TRADES}\0".encode())]
    assert len(asks) == 2  # asked at the start and again after the news
    kept = bars.timed(hot, line, "1m", start - timedelta(hours=1), start + timedelta(hours=1))
    assert [b.start.minute for b in kept] == [0, 1]
    paper.other(["4", "2", "-1", "2157", "x"], sent=False)  # the door's own reading is unchanged


def test_the_resident_stream_holds_every_polled_us_line_the_watched_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Out of session the stream is handed every US line the desk polls, MSFT among them."""
    handed: list[Line] = []

    def kept(_: Path, __: datetime, lines: list[Line], ___: object) -> dict[str, str]:
        handed.extend(lines)
        return {line.symbol: "no definition" for line in lines}

    monkeypatch.setattr(listing, "kept", kept)
    words = keeper_live.resident(
        tmp_path, tmp_path / keeper.HOT, datetime(2026, 11, 15, tzinfo=UTC)
    )
    us = [line for line in POLLED_LINES if line.venue == "US"]
    assert handed == us and "MSFT" in [line.symbol for line in handed]
    assert words == f"stream: 0 of {len(us)} US lines held, 0 minutes kept"


def test_a_minute_round_whose_lines_answer_slowly_ends_within_one_wait_and_keeps_both(
    tmp_path: Path,
) -> None:
    """Every history question took 30 s on 11 Dec, so two lines asked in turn overran the run:
    the due lines ask side by side, each on its own client id; one refused leaves the other kept."""
    now, both_in = datetime(2026, 11, 17, 10, tzinfo=UTC), threading.Barrier(2, timeout=30)
    hot, lines = tmp_path / keeper.HOT, [Line(f"M{n}", "LSE", "GBP", 1) for n in range(2)]
    seen: list[int] = []
    listed_on: list[int] = []  # the listing is read on an id the round holds, never a spare one

    def newest(line: Line, _c: str, _r: str, _n: int, door: paper.Door) -> tuple[Timed, ...]:
        both_in.wait()  # in turn, the first would wait for ever: the count of asks, not a clock
        seen.append(door.client)
        if line.symbol == "M1":
            raise ValueError("no market data")
        price = Decimal(250)
        return (Timed("1m", now - timedelta(minutes=1), price, price, price, price, 1),)

    def listed(*args: Any, **_: Any) -> dict[str, Listing | Unlisted]:
        listed_on.append(args[-1].client)
        return {
            ln.symbol: Listing(ln, "1", "LSE", 1, ((Decimal(0), Decimal("0.5")),)) for ln in lines
        }

    ask = live.minutes(tmp_path, hot, lambda _s: None, newest, listed)
    words, stale = keeper_live.minute_round(hot, lines, now, ask)
    assert len(stale) == 1 and stale[0].startswith("M1:") and "1 stale" in words
    assert sorted(seen) == sorted(live.MINUTE_CLIENTS) and set(listed_on) <= set(seen)
    assert len(bars.timed(hot, lines[0], "1m", now - timedelta(hours=1), now)) == 1


def test_a_minute_round_whose_line_answers_past_its_deadline_ends_in_time_naming_it_and_keeps_the_other(  # noqa: E501 - the box's named check
    tmp_path: Path,
) -> None:
    """124 failures in 24 h on 11 Dec: a history answer slower than the runner's 55 s killed the
    round with nothing kept: it waits only MINUTE_ROUND_SECONDS, names the unanswered line."""
    now, hot, held = datetime(2026, 11, 17, 10, tzinfo=UTC), tmp_path / keeper.HOT, Held("IDTL")
    lines = [Line("VUSA", "LSE", "GBP", 1), Line("IDTL", "LSE", "GBP", 1)]

    def ask(line: Line, _when: datetime) -> tuple[Timed, ...]:
        held.hold(line)
        price = Decimal(5)
        return (Timed("1m", now - timedelta(minutes=1), price, price, price, price, 1),)

    words, stale = keeper_live.minute_round(hot, lines, now, ask, held.wait)
    held.release.set()
    assert held.told == [keeper_live.MINUTE_ROUND_SECONDS] and "1 stale" in words
    assert stale == [f"IDTL: {keeper_live.UNANSWERED} {keeper_live.MINUTE_ROUND_SECONDS} s"]
    assert len(bars.timed(hot, lines[0], "1m", now - timedelta(hours=1), now)) == 1


def test_a_thin_line_with_a_clean_answer_older_than_two_minutes_is_quiet_while_a_busy_line_or_a_refused_one_is_missed(  # noqa: E501 - the box's named check
    tmp_path: Path,
) -> None:
    """17 Dec: 2MU and 5QQQ trade a few times an hour, so a clean answer ending 4 minutes ago is
    quiet, not missed; a line with a bar every minute, or a refused one, is still missed."""
    now, hot = datetime(2026, 11, 17, 10, tzinfo=UTC), tmp_path / keeper.HOT
    lines = [Line(s, "LSE", "GBP", 1) for s in ("THIN", "BUSY", "GONE")]
    price = Decimal(5)

    def bar(back: int) -> Timed:
        return Timed("1m", now - timedelta(minutes=back), price, price, price, price, 1)

    def ask(line: Line, _when: datetime) -> tuple[Timed, ...]:
        if line.symbol == "GONE":
            raise ValueError("no market data")
        gap = 5 if line.symbol == "THIN" else 1
        return tuple(bar(4 + gap * k) for k in range(3))

    stale, _ = keeper_live._asked(hot, lines, now, ask)
    assert [s.split(":")[0] for s in stale] == ["BUSY", "GONE"]


def test_a_five_minute_round_whose_line_answers_past_its_deadline_ends_in_time_naming_it_and_keeps_the_others(  # noqa: E501 - the box's named check
    tmp_path: Path,
) -> None:
    """red record job-keeper: one request that never answers held the whole round to the runner's
    240 s: with seven lines it ends at its own limit, names that line and keeps the six."""
    now, hot, held = datetime(2026, 11, 17, 10, tzinfo=UTC), tmp_path / keeper.HOT, Held("L3")
    lines = [Line(f"L{n}", "LSE", "GBP", 1) for n in range(7)]

    def ask(line: Line, when: datetime) -> tuple[Five, ...]:
        held.hold(line)
        price = Decimal(5)
        return (Five(when - timedelta(minutes=10), price, price, price, price, 1),)

    told = keeper_live.rounds(hot, lines, now, ask, lambda *_: (), keeper.SETTLED, held.wait)
    held.release.set()
    assert held.told == [keeper_live.FIVE_ROUND_SECONDS] and "6 of 7 lines kept" in told[0][0]
    assert "unanswered: L3; " in told[0][0]
    assert [bool(bars.sources(hot, line, bars.FIVE)) for line in lines] == [
        n != 3 for n in range(7)
    ]


def test_the_resident_stream_keeps_a_trade_that_comes_after_a_quiet_spell_and_the_doors_default_limit(  # noqa: E501 - the box's named check
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """red record job-keeper-live: a fake gateway falls silent past `live.QUIET` once and sends a
    trade only after the door's default limit has passed; the stream still keeps its minute."""
    monkeypatch.setattr(paper, "SECONDS", 0.15)
    monkeypatch.setattr(paper, "FILL_SECONDS", 0.1)
    monkeypatch.setattr(live, "QUIET", 0.1)
    stamp, got = 1794927600 + 10, threading.Event()  # 2026-11-17 15:00:10 UTC
    told = ["176|20261117 15:00:00 GMT", "9|1|7", "15|1|DU0000001"]
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)

    def gateway() -> None:
        conn, _ = server.accept()
        with conn:
            conn.recv(4096)
            conn.sendall(b"".join(paper.message(*m.split("|")) for m in told))
            time.sleep(0.6)  # silent past QUIET, then past the default limit of 0.25 s
            conn.sendall(paper.message(*f"46|1|1|48|10;5;{stamp}000;9;1.0;true".split("|")))
            got.wait(5)

    thread = threading.Thread(target=gateway)
    thread.start()
    monkeypatch.setattr(paper, "PORT", server.getsockname()[1])
    real, seen = paper.receive, threading.Event()

    def receive(wire: BinaryIO) -> list[str]:
        fields = real(wire)
        if fields[0] == "46":
            seen.set()
        return fields

    monkeypatch.setattr(paper, "receive", receive)
    start = datetime(2026, 11, 17, 15, 0, 30, tzinfo=UTC)
    after = iter(start + timedelta(seconds=60 * k) for k in range(1, 9))

    asked = []

    def clock() -> datetime:
        asked.append(1)
        assert len(asked) < 60, "the trade was never heard: the stream's reads died in the quiet"
        return next(after) if seen.is_set() else start

    line = next(ln for ln in TRADED if ln.venue == "US")
    found = {line: Listing(line, "1", "SMART", 1, ((Decimal(0), Decimal("0.01")),))}
    hot = tmp_path / keeper.HOT
    try:
        rounds, refused = keeper_live.hold(
            hot, found, clock, lambda t: t >= start + timedelta(minutes=2)
        )
    finally:
        got.set()
        thread.join()
        server.close()
    assert (rounds, refused) == (1, [])
    kept = bars.timed(hot, line, "1m", start - timedelta(hours=1), start + timedelta(hours=1))
    assert [(b.start.minute, int(b.close)) for b in kept] == [(0, 10)]


def test_a_line_refused_at_a_reconnect_is_asked_first_on_the_next_call(tmp_path: Path) -> None:
    hot, now = tmp_path / keeper.HOT, datetime(2026, 11, 17, 10, tzinfo=bars.EPOCH.tzinfo)
    lines = [Line(f"S{k}", "LSE", "GBP", 1) for k in range(10)]
    seen: list[str] = []
    price = Decimal(5)

    def ask(one: Line, when: datetime) -> tuple[Timed, ...]:
        seen.append(one.symbol)
        if one.symbol == "S0" and when == now:
            raise ValueError("IBKR error 162: historical data farm reconnecting")
        return (Timed("1m", when - timedelta(minutes=1), price, price, price, price, 1),)

    keeper_live.minute_round(hot, lines, now, ask)
    assert "S0" in seen
    seen.clear()
    later = now + timedelta(minutes=1)
    assert "S0" not in [ln.symbol for ln in keeper_live.due(lines, later)]  # a rota turn without S0
    keeper_live.minute_round(hot, lines, later, ask)
    assert (
        seen[0] == "S0"
        and len(bars.timed(hot, lines[0], "1m", now - timedelta(hours=1), later)) == 1
    )
    seen.clear()
    keeper_live.minute_round(hot, lines, later + timedelta(minutes=1), ask)
    assert "S0" not in seen[:1]  # kept: it is owed no more


def test_every_minute_of_london_hours_asks_london_lines_never_a_turn_on_a_shut_market(
    tmp_path: Path,
) -> None:
    """22 Dec: London's one-minute bars ran 17 minutes behind while the live round asked for no
    line at 09:04 and 09:05; its turns fell on US lines, shut until 14:30."""
    hot = tmp_path / keeper.HOT
    rota = (
        Line("ISF", "LSE", "GBP", 1),
        Line("VUSA", "LSE", "GBP", 1),
        Line("AAPL", "US", "USD", 1),
        Line("SPY", "US", "USD", 1),
    )
    price = Decimal(5)
    asked: dict[datetime, list[str]] = {}

    def ask(one: Line, when: datetime) -> tuple[Timed, ...]:
        asked.setdefault(when, []).append(one.symbol)
        return (Timed("1m", when - timedelta(minutes=1), price, price, price, price, 1),)

    start = datetime(2026, 12, 22, 10, 0, tzinfo=UTC)
    for minute in range(4):
        keeper_live.minute_round(hot, rota, start + timedelta(minutes=minute), ask)
    for minute in range(4):
        now = start + timedelta(minutes=minute)
        assert sorted(asked.get(now, [])) == ["ISF", "VUSA"], (now, asked)


def test_after_the_us_close_the_days_kept_minutes_are_still_read_for_folding(
    tmp_path: Path,
) -> None:
    hot, line = tmp_path / keeper.HOT, Line("SPY", "US", "USD", 1)
    during = datetime(2026, 12, 22, 20, 50, tzinfo=UTC)
    price = Decimal(500)

    def ask(one: Line, when: datetime) -> tuple[Timed, ...]:
        bars.timed(hot, one, "1m", when - timedelta(hours=1), when)
        return (Timed("1m", when - timedelta(minutes=1), price, price, price, price, 100),)

    keeper_live.minute_round(hot, (line,), during, ask)
    later = datetime(2026, 12, 22, 23, 0, tzinfo=UTC)
    assert len(keeper_live.streamed(hot, line, later)) == 1
    assert keeper_live.streamed(hot, line, datetime(2026, 12, 23, 14, 0, tzinfo=UTC)) == ()


def test_a_broker_minute_a_hundredfold_off_the_lines_other_minutes_is_not_kept_and_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """26 Dec (RB-703): the live one-minute bars the decisions read land unjudged, so one minute
    in pence among pounds stands as the line's newest price; it is refused and named instead."""
    now, hot, line = (
        datetime(2026, 11, 17, 10, tzinfo=UTC),
        tmp_path / keeper.HOT,
        Line("VUSA", "LSE", "GBP", 1),
    )
    price = Decimal(5)

    def bar(back: int, close: Decimal) -> Timed:
        return Timed("1m", now - timedelta(minutes=back), close, close, close, close, 1)

    def ask(_line: Line, _when: datetime) -> tuple[Timed, ...]:
        return (bar(4, price), bar(3, price), bar(2, price), bar(1, price * 100))

    stale, _ = keeper_live._asked(hot, [line], now, ask)
    held = bars.timed(hot, line, "1m", now - timedelta(hours=1), now)
    assert [b.close for b in held] == [price] * 3
    told = " ".join(stale) + capsys.readouterr().err
    assert "VUSA" in told and "09:59" in told, told
