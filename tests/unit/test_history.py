"""The broker's history: a line's daily bars read as the gateway recorded them, only before the
day asked, refused in the broker's words, paced, and never asked in a desk round."""

from __future__ import annotations

import io
import re
from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import BinaryIO

import pytest

from desk import conformance_tape, history, listing, live, paper
from desk.bars import Five
from desk.history import Busy
from desk.lines import LINES, POUND, STUDIED, Line
from desk.listing import Listing
from desk.rollup import Candle
from desk.store import Bar, Refused

VUAG = next(line for line in LINES if line.symbol == "VUAG")
IDTL = next(line for line in LINES if line.symbol == "IDTL")
AAPL = next(line for line in LINES if line.symbol == "AAPL")
#: As the real paper gateway answered VUAG on 16 November 2026 (six days of daily bars, the
#: last of them 13 November), the dates in its own form; the session of 16 November was open.
TAPE = "17|9001|20261106 01:00:00 MET|20261116 01:00:00 MET|3|20261112|110.7000|111.8400|110.2600|111.7800|36161|110.994|166|20261113|111.1200|111.6600|109.7400|110.2600|53638|110.947|161|20261116|110.5800|110.7600|109.5000|109.9400|32660|110.343|158"  # noqa: E501
NONE = "4|2|9001|200|No security definition has been found for the request"
EMPTY = "17|9001|20261106 01:00:00 MET|20261116 01:00:00 MET|0"
FEEDS = ("4|2|-1|2104|Market data farm connection is OK:eufarm", "9|1|7", "15|1|DU0000001")
DAY, SINCE = date(2026, 11, 16), date(2026, 11, 6)
MONDAY_NOON = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)


def conversation(*answers: str) -> io.BytesIO:
    told = ["176|20261116 17:35:08 Greenwich Mean Time", *FEEDS, *answers]
    return io.BytesIO(b"".join(paper.message(*m.split("|")) for m in told))


def test_the_ask_names_the_line_the_day_before_and_the_trades() -> None:
    fields = history.request(VUAG, DAY, SINCE)[4:].decode().split("\0")[:-1]
    assert fields[:3] == ["20", "9001", "0"] and fields[3:5] == ["VUAG", "STK"]
    assert fields[9:12] == ["SMART", "LSEETF", "GBP"]
    assert fields[15:19] == ["20261116 00:00:00 UTC", "1 day", "10 D", "1"]
    assert fields[19] == "TRADES"
    deep = history.request(IDTL, DAY, date(2020, 1, 1)).decode()
    assert "7 Y" in deep and "USD" in deep
    assert history.request(AAPL, DAY, SINCE).decode().count("SMART") == 1
    for frame, size in history.SIZES.items():
        assert f"\0{size}\0" in history.request(VUAG, DAY, SINCE, frame).decode()
    with pytest.raises(KeyError):
        history.request(VUAG, DAY, SINCE, "3m")
    pair = history.request(POUND, DAY, SINCE)[4:].decode().split(chr(0))[:-1]
    assert pair[3:5] == ["GBP", "CASH"] and pair[9:12] == ["IDEALPRO", "", "USD"]
    assert pair[19] == "MIDPOINT"
    forex = conversation("17|9001|a|b|1|20261112|1.3|1.4|1.2|1.3|-1|1.3|-1")
    paper.start(forex, lambda _: None)
    got = history.ask(forex, lambda _: None, POUND, DAY, SINCE)
    assert not isinstance(got, Refused) and [b.volume for b in got if isinstance(b, Bar)] == [0]


def test_the_bars_are_those_from_since_and_before_the_day_asked() -> None:
    wire = conversation(TAPE)
    paper.start(wire, lambda _: None)
    got = history.ask(wire, lambda _: None, VUAG, DAY, SINCE)
    assert not isinstance(got, Refused)
    assert [bar.day for bar in got if isinstance(bar, Bar)] == [
        date(2026, 11, 12),
        date(2026, 11, 13),
    ]
    prices = [Decimal(p) for p in ("111.12", "111.66", "109.74", "110.26")]
    assert got[1] == Bar(date(2026, 11, 13), prices[0], prices[1], prices[2], prices[3], 53638)


def test_a_volume_the_broker_gives_as_a_decimal_is_read_in_whole_shares() -> None:
    """IBKR gives a volume as a decimal where shares trade in parts (the greenkeeper's run of 28
    Nov died on '2831.4'): read once here, to the nearest whole share; -1 is none; else refused."""
    for given, read in (("2831.4", 2831), ("2831.5", 2832), ("53638", 53638), ("-1", 0)):
        wire = conversation(TAPE.replace("|53638|", f"|{given}|"))
        paper.start(wire, lambda _: None)
        got = history.ask(wire, lambda _: None, VUAG, DAY, SINCE)
        assert isinstance(got, tuple) and got[1].volume == read
    wire = conversation(TAPE.replace("|53638|", "|1e9|"))
    paper.start(wire, lambda _: None)
    with pytest.raises(ValueError, match="'1e9' is no plain number"):
        history.ask(wire, lambda _: None, VUAG, DAY, SINCE)


def test_a_line_the_broker_will_not_give_is_refused_in_its_words() -> None:
    wire = conversation(NONE)
    paper.start(wire, lambda _: None)
    got = history.ask(wire, lambda _: None, VUAG, DAY, SINCE)
    assert got == Refused("the broker's 200: No security definition has been found for the request")


def test_a_count_that_does_not_fit_the_bars_is_refused_loudly() -> None:
    wire = conversation(TAPE.replace("|3|", "|4|"))
    paper.start(wire, lambda _: None)
    with pytest.raises(ValueError, match="shape the desk does not read"):
        history.ask(wire, lambda _: None, VUAG, DAY, SINCE)


def test_each_line_is_asked_as_its_own_client_unheld_by_the_small_bar_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    waits: list[float] = []
    wire = conversation(TAPE, NONE.replace("9001", "9002"))
    monkeypatch.setattr(paper, "dial", lambda talk: talk(wire, lambda _: None))
    got = history.gather((VUAG, IDTL), DAY, SINCE, MONDAY_NOON, waits.append)
    assert waits == [] and history.CLIENT == 225
    assert isinstance(got[IDTL], Refused) and got[VUAG] != got[IDTL]


class Gateway(io.BytesIO):
    """A gateway that speaks on a clock: each message (at its second) is read once the clock has
    reached it, and its words run out into the socket's silence at the ANSWER_SECONDS limit."""

    def __init__(self, *timed: tuple[float, str]) -> None:
        super().__init__()
        self.now, self.script, self.held = 0.0, list(timed), b""

    def clock(self) -> float:
        return self.now

    def read(self, size: int | None = -1) -> bytes:
        if not self.held:
            if not self.script:
                self.now = float(history.ANSWER_SECONDS)
                raise TimeoutError("timed out")
            at, text = self.script.pop(0)
            self.now, self.held = at, paper.message(*text.split("|"))
        got, self.held = self.held[: size or 0], self.held[size or 0 :]
        return got


def test_an_answer_at_thirty_seconds_is_kept_and_a_silent_line_costs_no_other_line(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """11 Dec 23:56: IDTL's bars came at 30.2 s and AAPL's never; the old ask ended at 30 s, lost
    IDTL and left every line after it unasked. Now the lines are asked side by side, the answers
    read by id, and only the line unheard is named, within ANSWER_SECONDS (also against news)."""
    head = [(0.0, "176|20261116 17:35:08 Greenwich Mean Time"), *((0.0, f) for f in FEEDS)]
    news = [(10.0 * n, FEEDS[0]) for n in range(4, 9)]
    for tail in ([], news):
        gate = Gateway(*head, (3.0, TAPE.replace("9001", "9002")), (30.2, TAPE), *tail)
        monkeypatch.setattr(paper, "dial", lambda talk, g=gate: talk(g, lambda _: None))
        lines = (IDTL, VUAG, AAPL)  # VUAG answers first, IDTL after it, AAPL never
        got = history.gather(lines, DAY, SINCE, MONDAY_NOON, clock=gate.clock)
        for one in lines[:2]:
            kept = got[one]
            assert not isinstance(kept, Refused) and len(kept) == 2
        assert got[AAPL] == Refused(
            f"AAPL: no 1d bars heard in {history.ANSWER_SECONDS} s of asking"
        )
        assert gate.now <= history.ANSWER_SECONDS + 10  # the news reads end by the clock


def test_a_history_ask_that_hears_no_answer_in_its_wait_is_that_lines_named_fault() -> None:
    """O370, 8 Dec: a broken US farm's news kept the keeper's read alive until its job was killed.
    Past ANSWER_SECONDS, or a silent gateway, the ask is its line's named fault, the answer
    unheard whatever the news."""
    head = [(0.0, "176|20261116 17:35:08 Greenwich Mean Time"), *((0.0, f) for f in FEEDS)]
    for tail in ([(10.0 * n, FEEDS[0]) for n in range(1, 9)], []):
        gate = Gateway(*head, *tail)
        paper.start(gate, lambda _: None)
        with pytest.raises(history.Unheard, match="AAPL: no 1d bars heard in 45 s of asking"):
            history.ask(gate, lambda _: None, AAPL, DAY, SINCE, clock=gate.clock)


def test_nothing_is_asked_in_a_desk_round(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(conformance_tape, "ROUNDS", ((time(9, 0), time(9, 30)),))
    moment = datetime(2026, 11, 16, 9, 10, tzinfo=UTC)
    with pytest.raises(Busy, match="09:00-09:30"):
        history.gather((VUAG,), DAY, SINCE, moment)
    assert history.quiet(datetime(2026, 11, 16, 8, 10, tzinfo=UTC))
    monkeypatch.undo()
    monkeypatch.setattr(paper, "dial", lambda _: pytest.fail("dialled in a desk round"))
    for hour, minute in ((8, 0), (8, 29), (14, 30), (14, 59)):
        with pytest.raises(Busy):
            history.gather((VUAG,), DAY, SINCE, datetime(2026, 11, 16, hour, minute, tzinfo=UTC))
    assert history.quiet(datetime(2026, 11, 16, 8, 30, tzinfo=UTC))


def test_a_pull_fills_the_gaps_only_unheld_and_resumes_after_a_stop() -> None:
    done: set[history.Ask] = {(VUAG, "1d")}
    asked: list[history.Ask] = []

    def fetch(line: Line, frame: str) -> Refused:
        asked.append((line, frame))
        return Refused("none")

    def keep(line: Line, frame: str, _: object) -> None:
        done.add((line, frame))

    everything = len(history.PULLED) * 2
    first = history.plan((VUAG, IDTL), done)
    assert not {f for _, f in first} & {"1h", "4h", "1wk"}  # rolled up locally, not asked
    assert len(first) == everything - 1 and (VUAG, "1d") not in first
    assert history.pull(first, fetch, keep, limit=4) == 4
    assert len(done) == 5
    rest = history.plan((VUAG, IDTL), done)
    assert history.pull(rest, fetch, keep) == everything - 5
    assert len(set(asked)) == len(asked) == everything - 1 and not history.plan((VUAG, IDTL), done)


def test_a_run_asks_each_timeframe_over_one_conversation_and_not_in_a_round(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    kept: dict[history.Ask, object] = {}
    sent: list[bytes] = []
    wire = conversation(TAPE, EMPTY, NONE)
    monkeypatch.setattr(paper, "dial", lambda talk: talk(wire, sent.append))
    asks = [(VUAG, "1d"), (VUAG, "1wk")]
    keep = lambda line, frame, got: kept.update({(line, frame): got})  # noqa: E731
    assert history.run(asks, keep, DAY, MONDAY_NOON, lambda _: None) == 2
    assert (
        history.REACH.keys() == history.SIZES.keys() and "\0" + "365 D" + "\0" in sent[-1].decode()
    )
    first_page = kept[(VUAG, "1d")]
    assert isinstance(first_page, tuple) and len(first_page) == 2  # the second page was empty
    assert isinstance(kept[(VUAG, "1wk")], Refused) and "\0" + "1 week" + "\0" in sent[-1].decode()
    stamp = int(datetime(2026, 11, 12, 9, 30, tzinfo=UTC).timestamp())
    timed = conversation(TAPE.replace("20261112", str(stamp)))
    paper.start(timed, lambda _: None)
    got = history.ask(timed, sent.append, VUAG, DAY, SINCE, "5m")
    first = datetime(2026, 11, 12, 9, 30, tzinfo=UTC)
    prices = [Decimal(p) for p in ("110.70", "111.84", "110.26", "111.78")]
    assert isinstance(got, tuple) and got[0] == Candle(
        first, prices[0], prices[1], prices[2], prices[3], 36161, "ibkr"
    )
    assert "\0" + "5 mins" + "\0" in sent[-1].decode() and b"TRADES\0" + b"2\0" in sent[-1]
    odd = conversation(TAPE.replace("20261112", "20261112 09:30:00"))
    paper.start(odd, lambda _: None)
    with pytest.raises(ValueError, match="no epoch seconds"):
        history.ask(odd, sent.append, VUAG, DAY, SINCE, "5m")
    with pytest.raises(Busy):
        history.run(asks, keep, DAY, datetime(2026, 11, 16, 8, 0, tzinfo=UTC))


def test_a_pull_that_reaches_a_desk_round_asks_no_more(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(paper, "dial", lambda talk: talk(conversation(TAPE, EMPTY, NONE), print))
    ticks = iter([0.0, 0.0, 600.0, 600.0, 600.0])  # begun, then ten minutes on: 08:05 is a round
    kept: list[history.Ask] = []
    keep = lambda line, frame, _: kept.append((line, frame))  # noqa: E731
    asks = [(VUAG, "1d"), (VUAG, "1wk"), (IDTL, "1d")]
    at = datetime(2026, 11, 16, 7, 55, tzinfo=UTC)
    assert history.run(asks, keep, DAY, at, lambda _: None, clock=lambda: next(ticks)) == 1
    assert kept == asks[:1]


def test_a_pull_and_a_live_round_in_one_process_each_start_as_their_own_client(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    sent: list[bytes] = []
    five = Five(MONDAY_NOON, *(Decimal(1),) * 4, 1)
    pence = Listing(VUAG, "1", "LSE", 1, ((Decimal(0), Decimal("0.5")),))

    def newest(_l: Line, _c: str, _r: str, _n: int, door: paper.Door) -> tuple[Five, ...]:
        paper.start(conversation(), sent.append, door)
        return (five,)

    monkeypatch.setattr(paper, "dial", lambda talk: talk(conversation(TAPE), sent.append))
    ask = live.ibkr(tmp_path, lambda _: None, newest, lambda *_, **__: {"VUAG": pence})
    for first in (history, live):  # both orders
        sent.clear()
        for one in (first, live if first is history else history):
            if one is history:
                history.gather((VUAG,), DAY, SINCE, MONDAY_NOON, lambda _: None)
            else:
                ask(VUAG, MONDAY_NOON + timedelta(minutes=5))
        ids = [m[4:].decode().split("\0")[2] for m in sent if m[4:6] == b"71"]
        assert ids == [str(first.CLIENT), str(live.CLIENT if first is history else history.CLIENT)]
    modules = [
        (Path(__file__).parents[2] / "desk" / f"{n}.py").read_text("utf-8")
        for n in ("history", "live")
    ]
    assert not any(re.search(r"paper\.(CLIENT|APART)\s*=", text) for text in modules)


def test_a_walk_back_pages_before_each_page_until_one_is_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: list[bytes] = []
    waits: list[float] = []
    wire = conversation(TAPE, TAPE.replace("202611", "202501"), EMPTY)
    monkeypatch.setattr(paper, "dial", lambda talk: talk(wire, sent.append))
    kept: list[object] = []
    keep = lambda _l, _f, got: kept.append(got)  # noqa: E731
    assert history.run([(VUAG, "1d")], keep, DAY, MONDAY_NOON, waits.append) == 1
    ends = [re.search(r"\d{8} 00:00:00 UTC", m.decode()) for m in sent if b"UTC" in m]
    assert [e.group()[:8] if e else "" for e in ends] == ["20261116", "20251116", "20241116"]
    assert waits == [] and len(kept[0]) == 5  # type: ignore[arg-type]


def test_only_a_pacing_refusal_from_the_broker_slows_the_pull(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pacing = "4|2|9001|162|Historical Market Data Service error: request pacing violation"
    waits: list[float] = []
    wire = conversation(NONE, pacing, TAPE, EMPTY)
    monkeypatch.setattr(paper, "dial", lambda talk: talk(wire, lambda _: None))
    asks = [(VUAG, "1m"), (VUAG, "1d"), (IDTL, "1d")]
    kept: list[object] = []
    keep = lambda _l, _f, got: kept.append(got)  # noqa: E731
    assert history.run(asks, keep, DAY, MONDAY_NOON, waits.append) == 3
    assert waits == [history.PACING]  # the "no security" refusal did not slow it; pacing did


def test_a_line_is_asked_under_the_brokers_own_spelling() -> None:
    rolls = Line("RR", "LSE", "GBP", 1)
    assert history.request(rolls, DAY, SINCE)[4:].decode().split("\0")[3] == "RR."


def test_the_monitors_broker_gives_finished_bars_in_pounds_and_refuses_in_words(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    pence = Listing(VUAG, "1", "LSE", 100, ((Decimal(0), Decimal("0.5")),))
    monkeypatch.setattr(listing, "kept", lambda *_: {"VUAG": pence})
    first = datetime(
        2026, 11, 16, 11, 0, tzinfo=UTC
    )  # the 11:00 bar ended, the 12:00 one still forms
    wire = conversation(
        TAPE.replace("20261112", str(int(first.timestamp()))).replace(
            "20261113", str(int((first + timedelta(hours=1)).timestamp()))
        )
    )
    monkeypatch.setattr(paper, "dial", lambda talk: talk(wire, lambda _: None))
    pull = history.recent(MONDAY_NOON + timedelta(minutes=20), tmp_path, lambda _: None)
    got = pull(VUAG, "30m")
    assert isinstance(got, list) and [b.start for b in got] == [first]
    assert got[0].open == Decimal("1.107") and "rolled up" in str(pull(VUAG, "1h"))
    assert isinstance(pull(VUAG, "1d"), Refused)
    assert "not asked" in str(history.recent(MONDAY_NOON.replace(hour=8), tmp_path)(VUAG, "5m"))


def test_the_monitors_broker_answers_a_studied_line_never_refusing_its_unit(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    studied = STUDIED[0]
    first = datetime(2026, 11, 16, 11, 0, tzinfo=UTC)
    rows = {studied.symbol: Listing(studied, "1", "LSE", 1, ((Decimal(0), Decimal("0.5")),))}
    monkeypatch.setattr(
        listing,
        "kept",
        lambda _r, _n, lines, _d=None: {
            k: v for k, v in rows.items() if k in {x.symbol for x in lines}
        },
    )
    wire = conversation(TAPE.replace("20261112", str(int(first.timestamp()))))
    monkeypatch.setattr(paper, "dial", lambda talk: talk(wire, lambda _: None))
    got = history.recent(MONDAY_NOON + timedelta(minutes=20), tmp_path, lambda _: None)(
        studied, "30m"
    )
    assert isinstance(got, list) and [b.start for b in got] == [first]


def test_the_keepers_broker_prices_a_studied_lines_daily_bars_never_refusing_its_unit(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    studied = STUDIED[0]
    rows = {
        x.symbol: Listing(x, "1", "LSE", 1, ((Decimal(0), Decimal("0.5")),))
        for x in (VUAG, studied)
    }
    monkeypatch.setattr(
        listing,
        "kept",
        lambda _r, _n, lines, _d=None: {
            k: v for k, v in rows.items() if k in {x.symbol for x in lines}
        },
    )
    bar = Bar(MONDAY_NOON.date(), Decimal(1), Decimal(2), Decimal(1), Decimal(2), 1)
    got = history.priced(tmp_path, MONDAY_NOON, {VUAG: [bar], studied: [bar]}, paper.Door(1))
    assert all(isinstance(a, list) for a in got.values()) and set(got) == {VUAG, studied}


def test_a_monitor_pass_that_reaches_a_desk_round_asks_the_broker_no_more(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    dialled: list[object] = []
    monkeypatch.setattr(paper, "dial", lambda talk: dialled.append(talk))
    ticks = iter((0.0, 1800.0))  # made at 07:30, its first ask half an hour on: the 08:00 round
    pull = history.recent(
        MONDAY_NOON.replace(hour=7, minute=30), tmp_path, clock=lambda: next(ticks)
    )
    assert "not asked" in str(pull(VUAG, "5m")) and not dialled


def test_the_brokers_first_bar_of_a_line_is_asked_and_read_as_its_day() -> None:
    #: O75, 28 Nov: as paper 4002 answered FERG (10 March 2021, 14:30 UTC, NYSE's open); every
    #: hole of FERG's, DATA's, POLN's, SUPN's and PNN's lies before its first bar, and a page
    #: wholly before it the broker never answers (150 s silent), so it is asked, not waited on
    ferg, rolls = Line("FERG", "US", "USD", 1), Line("RR", "LSE", "GBP", 1)
    sent: list[bytes] = []
    wire = conversation(f"88|{history.ID}|1615386600")
    paper.start(wire, sent.append)
    assert history.first(wire, sent.append, ferg) == date(2021, 3, 10)
    #: answered, the question is closed: the broker keeps it open under its number, and the next
    #: line's was refused 321 'Duplicate head time stamp query' (paper 4002, 28 Nov 22:0x)
    assert sent[-1] == paper.message(history.HEAD_DONE, history.ID)
    asked = sent[-2][4:].decode().split("\0")[:-1]
    assert asked[:2] == ["87", str(history.ID)] and asked[3:5] == ["FERG", "STK"]
    assert asked[-3:] == ["1", "TRADES", "2"]  # trading hours, the trades, epoch seconds
    refused = conversation(NONE)
    paper.start(refused, lambda _: None)
    got = history.first(refused, lambda _: None, rolls)
    assert isinstance(got, Refused) and "200" in got.reason
    with pytest.raises(ValueError, match="first bar"):
        bad = conversation(f"88|{history.ID}|soon")
        paper.start(bad, lambda _: None)
        history.first(bad, lambda _: None, ferg)


def test_the_first_bars_are_asked_on_one_conversation_and_never_in_a_desk_round(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ferg, rolls = Line("FERG", "US", "USD", 1), Line("RR", "LSE", "GBP", 1)
    wire = conversation(f"88|{history.ID}|1615386600", NONE)
    dials: list[int] = []

    def dial(
        talk: Callable[[io.BytesIO, paper.Send], object], seconds: float | None = None
    ) -> object:
        dials.append(1 if seconds is None or seconds > 30 else 0)
        return talk(wire, lambda _: None)

    monkeypatch.setattr(paper, "dial", dial)
    #: a line the broker refuses has no first bar known: its pages are asked as before
    assert history.firsts((ferg, rolls), MONDAY_NOON, paper.Door(231)) == {
        "FERG": date(2021, 3, 10)
    }
    assert dials == [1]
    monkeypatch.setattr(conformance_tape, "ROUNDS", ((time(9, 0), time(9, 30)),))
    monkeypatch.setattr(paper, "dial", lambda *_: pytest.fail("dialled in a desk round"))
    with pytest.raises(Busy, match="09:00-09:30"):
        history.firsts((ferg,), datetime(2026, 11, 16, 9, 10, tzinfo=UTC), paper.Door(231))


def test_the_history_client_keeps_no_unused_lacks_question() -> None:
    """The archive question `lacks` had no caller since #751: the client defines none."""
    assert not hasattr(history, "lacks")


def test_the_first_bars_wait_for_the_history_farm_at_each_step_and_for_every_line(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """24 Dec: the greenkeeper died five times in a day on 'firsts.<locals>.talk waited 30 s at
    each step: timed out', while the broker's history farm takes 30.2 to 30.3 s to answer."""
    lines = tuple(Line(f"S{k}", "US", "USD", 1) for k in range(10))
    given: list[tuple[float, float]] = []

    def dial(
        talk: Callable[[BinaryIO, paper.Send], object], seconds: float | None = None
    ) -> object:
        own = talk.seconds if isinstance(talk, paper.Slow) else None
        step = seconds if seconds is not None else (own or paper.SECONDS)
        limit = own or max(step, paper.FILL_SECONDS + paper.SECONDS)
        given.append((step, limit))
        return {}

    monkeypatch.setattr(paper, "dial", dial)
    history.firsts(lines, datetime(2026, 11, 16, 12, 0, tzinfo=UTC), paper.Door(231))
    assert given, "no conversation was held"
    assert all(step >= history.ANSWER_SECONDS for step, _ in given), given
    assert sum(limit for _, limit in given) >= len(lines) * history.ANSWER_SECONDS, given
