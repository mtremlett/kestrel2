"""watch: one look reads each trading line's newest ended bar, or says why not; a crash, as
the market trades or as its day ended, halts all buying at once, he is told once and the
halt says why; only a day that ends clear lifts it; a black swan
is his alone, and is read twice before any sale; one line's emergency halts nothing; a
market that cannot be read is never calm."""

from __future__ import annotations

import csv
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from itertools import count
from pathlib import Path
from unittest.mock import Mock

import pytest

from desk import bars, goflat, halt, handpark, keeper, messenger, venues, watch
from desk.bars import Five
from desk.emergency import Level
from desk.lines import LINES, YARDSTICK, Line
from desk.store import Bar

#: Three whole sessions of both venues: London 08:00 to 16:30 UTC, New York 14:30 to 21:00.
WED, THU, FRI = (date(2025, 11, day) for day in (12, 13, 14))
THIN, TRIPLE = Line("THIN", "LSE", "GBP", 1), Line("THREE", "LSE", "GBP", 3)
ONE = Line("ONE", "US", "USD", 1)
SPY = next(line for line in LINES if line.symbol == "SPY")  #: New York's index line
CALM = (100,) * 21  #: the market's daily closes up to the Tuesday before; a fall reads twenty


@pytest.fixture(autouse=True)
def _tuesday(tmp_path: Path) -> None:
    """The store holds the last bar of each market's session before the first: each ended calm."""
    _trade(tmp_path, YARDSTICK, {"16:25": 100}, date(2025, 11, 11))
    _trade(tmp_path, SPY, {"20:55": 100}, date(2025, 11, 11))


def _at(clock: str, day: date = WED) -> datetime:
    return datetime.combine(day, time.fromisoformat(clock), UTC)


def _flat(close: int | str) -> tuple[Decimal, Decimal, Decimal, Decimal, int]:
    """A bar's prices and volume, with every price its close."""
    return (Decimal(close),) * 4 + (1,)


def _daily(
    day: date = WED, market: Sequence[int] = CALM, us: bool = False
) -> dict[Line, list[Bar]]:
    """Each line's daily bars before a day, every close 100 but the markets' own; New York's
    index line among them if us."""
    kept = {}
    for line in (THIN, TRIPLE, YARDSTICK, ONE, *([SPY] if us else [])):
        closes = market if line in (YARDSTICK, SPY) else CALM[1:]
        days = venues.sessions(line.venue, day - timedelta(days=60), day)[-len(closes) - 1 : -1]
        kept[line] = [Bar(on, *_flat(c)) for on, c in zip(days, closes, strict=True)]
    return kept


def _trade(tmp: Path, line: Line, closes: Mapping[str, int | str], day: date = WED) -> None:
    """The line's five-minute bars into the fast store, each by the clock it starts at."""
    with bars.writing(tmp / keeper.HOT) as round_:
        round_.five(line, [Five(_at(at, day), *_flat(c)) for at, c in closes.items()])


def _look(
    tmp: Path, clock: str, post: Mock, day: date = WED, market: Sequence[int] = CALM
) -> watch.Look:
    return watch.look(tmp / "desk", tmp / keeper.HOT, _daily(day, market), _at(clock, day), post)


def _names(tmp: Path) -> list[str]:
    return [told.name for told in messenger.deliveries(tmp / "desk")]


def test_a_look_reads_each_trading_line_at_its_newest_ended_bar_or_says_why_not(
    tmp_path: Path,
) -> None:
    hot, daily = tmp_path / keeper.HOT, _daily()
    _trade(tmp_path, YARDSTICK, {"08:00": 99, "10:00": 98, "10:05": 95})
    _trade(tmp_path, THIN, {"08:30": 97})
    _trade(tmp_path, ONE, {"14:30": 99, "16:40": 96})
    early = watch.read(hot, daily, _at("08:03"))  #: no bar has ended yet, and none is late
    assert early.falls == () and set(early.unread) == {YARDSTICK, THIN, TRIPLE}
    assert early.blind is None, "blind before any bar could have ended"
    seen = watch.read(hot, daily, _at("10:07"))
    #: 10:05's bar has not ended (it would be a crash); THIN last traded at 08:30, and its
    #: venue has been heard from since; THREE, never in the store, has no bar
    assert {f.line: f.day for f in seen.falls} == {
        YARDSTICK: Decimal("0.02"),
        THIN: Decimal("0.03"),
    }
    assert list(seen.unread) == [TRIPLE] and "no bar" in seen.unread[TRIPLE]
    crash = watch.read(hot, daily, _at("10:10"))  #: ended, and read
    assert crash.falls[-1].level is Level.CRASH and crash.blind is None
    assert watch.read(hot, daily, _at("10:25")).falls == crash.falls, "fifteen minutes is not late"
    quiet = watch.read(hot, daily, _at("10:26"))  #: nothing from London for over fifteen
    assert quiet.falls == () and set(quiet.unread) == {YARDSTICK, THIN, TRIPLE}
    assert quiet.blind is not None and "nothing heard of VUAG since 10:10 UTC" in quiet.blind
    _trade(tmp_path, THIN, {"10:25": 96})  #: London is heard from, the market itself is not
    deaf = watch.read(hot, daily, _at("10:31"))
    assert [f.line for f in deaf.falls] == [THIN] and deaf.blind == quiet.blind
    fresh = {f"{h:02}:{m:02}": 99 for h in range(16, 17) for m in range(0, 30, 5)}
    _trade(tmp_path, YARDSTICK, fresh)  #: bars to the close keep it watched, never blind
    assert all(watch.read(hot, daily, _at(c)).blind is None for c in ("16:10", "16:25", "16:34"))
    _trade(tmp_path, YARDSTICK, {"16:05": 99})  #: the closing auction makes no bar: none is late
    assert watch.read(hot, daily, _at("16:34")).blind is None, "blind in the closing auction"
    #: London shut and New York open: its line is read, and no market is owed
    evening = watch.read(hot, daily, _at("16:46"))
    assert {f.line: f.day for f in evening.falls} == {ONE: Decimal("0.04")}
    assert evening.unread == {} and evening.blind is None
    night = watch.read(hot, daily, _at("22:00"))
    assert (night.falls, night.unread, night.cash) == ((), {}, False)
    lone = {line: kept for line, kept in daily.items() if line != YARDSTICK}
    for kept, now in ((daily, datetime(2025, 11, 12, 10, 7)), (lone, _at("10:07"))):
        with pytest.raises(ValueError, match="no look at 2025-11-12 10:07"):
            watch.read(hot, kept, now)


def test_a_crash_halts_all_buying_at_once_tells_him_once_and_the_halt_says_why(
    tmp_path: Path,
) -> None:
    root, post = tmp_path / "desk", Mock(side_effect=count(1))
    _trade(tmp_path, YARDSTICK, {"10:00": 95, "10:05": 97, "11:00": 94, "16:25": 94})
    down = _look(tmp_path, "10:05", Mock(side_effect=messenger.Undelivered("no line")))
    assert down.unsent == {"watch 2025-11-12 10:05 CRASH": "no line"}, "door down: halted, named"
    (called,) = halt.in_force(root)
    fall = watch.read(tmp_path / keeper.HOT, _daily(), _at("10:05")).falls[0]
    assert (called.at, called.why) == (_at("10:05"), fall.words())
    assert (called.by, called.his) == (watch.WATCH, False)
    assert "CRASH" in called.why and "5.0% below its last close" in called.why
    #: the next look reads no crash: the halt stands, and he is owed its message all the same
    assert not _look(tmp_path, "10:10", post).cash and halt.in_force(root) == (called,)
    (told,) = messenger.deliveries(root)
    assert told.name == "watch 2025-11-12 10:05 CRASH" and told.text.startswith(called.why)
    assert "DONE: a halt is in force" in told.text
    _look(tmp_path, "10:15", post)
    assert halt.kept(root) == (called,) and post.call_count == 1, "called or told twice"
    #: lifted by hand while a bar of the day still raises it: called again, and he is told
    halt.lift(root, called, _at("10:50"), "his word")
    _look(tmp_path, "11:05", post)
    (again,) = halt.in_force(root)
    assert again.at == _at("11:05") and (again.by, again.his) == (watch.WATCH, False)
    assert _names(tmp_path) == [told.name, "watch 2025-11-12 11:05 CRASH"]


def test_a_message_his_phone_did_not_take_still_returns_the_look_so_the_rounds_go(
    tmp_path: Path,
) -> None:
    root, post = tmp_path / "desk", Mock(side_effect=[messenger.Undelivered("no line"), 7])
    _trade(tmp_path, YARDSTICK, {"10:00": 95})
    _trade(tmp_path, TRIPLE, {"10:00": 70})
    seen = _look(tmp_path, "10:05", post)  #: a crash, and one line's emergency: two owed
    assert seen.unsent == {"watch 2025-11-12 10:05 CRASH": "no line"} and halt.in_force(root)
    assert _names(tmp_path) == ["watch 2025-11-12 THREE EMERGENCY"], "the later one untried"
    assert not _look(tmp_path, "10:10", Mock(side_effect=count(1))).unsent
    assert _names(tmp_path) == ["watch 2025-11-12 10:05 CRASH", "watch 2025-11-12 THREE EMERGENCY"]


def test_a_crash_halt_cancels_the_working_buys_at_the_broker_once(tmp_path: Path) -> None:
    _trade(tmp_path, YARDSTICK, {"10:00": 95, "10:05": 97, "11:00": 94, "16:25": 94})
    broker = Mock(cancel=Mock(return_value=("b1",)))
    for clock in ("10:05", "10:10"):
        post = Mock(side_effect=count(1))
        watch.look(
            tmp_path / "desk", tmp_path / keeper.HOT, _daily(), _at(clock), post, lambda: broker
        )
    assert len(halt.in_force(tmp_path / "desk")) == 1 and broker.cancel.call_count == 1


def test_a_crash_the_desk_slept_through_is_halted_whenever_it_next_looks(
    tmp_path: Path,
) -> None:
    root, post = tmp_path / "desk", Mock(side_effect=count(1))
    _trade(tmp_path, YARDSTICK, {"13:50": 99})
    _look(tmp_path, "13:55", post)  #: calm, and then the desk is down as the market falls
    _trade(tmp_path, YARDSTICK, {"15:00": 95, "15:05": 99, "16:20": 99})  #: and comes back
    for clock in ("16:36", "17:00"):  #: one bar read a crash; the day's last has not landed
        _look(tmp_path, clock, post)
    (slept,) = halt.in_force(root)
    assert slept.at == _at("16:36") and "5.0% below its last close" in slept.why
    assert _names(tmp_path) == ["watch 2025-11-12 16:36 CRASH", "watch 2025-11-12 end unread"]
    _trade(tmp_path, YARDSTICK, {"16:25": 99})  #: it lands: the day ended clear after all
    _look(tmp_path, "07:55", post, THU, (*CALM, 99))
    assert halt.in_force(root) == (), "a day read to have ended clear did not lift its halt"
    _trade(tmp_path, YARDSTICK, {"16:25": 95}, THU)  #: a day that fell at its last bar alone
    _look(tmp_path, "20:00", post, THU, (*CALM, 99))  #: seen that evening, London long shut
    (ended,) = halt.in_force(root)
    assert ended.at == _at("20:00", THU) and "4.0% below its last close" in ended.why
    assert _names(tmp_path)[2:] == ["watch 2025-11-12 16:36 lifted", "watch 2025-11-13 20:00 CRASH"]


def test_a_us_crash_read_after_london_shuts_halts_buying(tmp_path: Path) -> None:
    """London shut and New York trading, the S&P 500 there read at a crash halts all buying,
    and London's day, read to have ended clear before it fell, lifts nothing."""
    root, post, daily = tmp_path / "desk", Mock(side_effect=count(1)), _daily(us=True)
    _trade(tmp_path, YARDSTICK, {"16:25": 100})  #: London ended the day clear
    _trade(tmp_path, SPY, {"15:00": 100, "17:55": 95})
    for clock in ("18:00", "18:05"):
        watch.look(root, tmp_path / keeper.HOT, daily, _at(clock), post)
    (called,) = halt.in_force(root)
    assert (called.at, called.by, called.his) == (_at("18:00"), watch.WATCH, False)
    assert called.why.startswith("CRASH") and "SPY, on 2025-11-12, is" in called.why
    assert _names(tmp_path) == ["watch 2025-11-12 18:00 CRASH"], "lifted and called again"


def test_a_us_crash_halt_stays_until_new_york_ends_a_session_clear(tmp_path: Path) -> None:
    """A halt New York's crash called is lifted only once New York, too, has ended a session
    clear since: ends before it lift nothing, nor does New York's end unread, which is told."""
    root, post = tmp_path / "desk", Mock(side_effect=count(1))

    def look(clock: str, day: date) -> tuple[halt.Halt, ...]:
        watch.look(root, tmp_path / keeper.HOT, _daily(day, us=True), _at(clock, day), post)
        return halt.in_force(root)

    _trade(tmp_path, YARDSTICK, {"16:25": 100})  #: London ended Wednesday clear
    _trade(tmp_path, SPY, {"15:00": 100, "17:55": 95, "20:55": 95})  #: New York ended at its crash
    _trade(tmp_path, YARDSTICK, {"08:25": 100, "16:25": 100}, THU)  #: and London Thursday clear
    (called,) = look("18:00", WED)
    _trade(tmp_path, SPY, {"17:55": 100})  #: its crash bar read again, recovered
    assert look("18:05", WED) == (called,), "lifted mid-session by ends before the crash"
    assert look("08:30", THU) == (called,), "lifted before New York ended a session clear"
    assert look("21:30", THU) == (called,), "lifted on New York's end unread"
    _trade(tmp_path, SPY, {"20:55": 100}, THU)  #: New York ended Thursday clear
    assert look("21:35", THU) == ()
    (lifted,) = halt.kept(root)
    assert lifted.lifted is not None and lifted.lifted[::2] == (_at("21:00", THU), watch.WATCH)
    assert _names(tmp_path) == [
        "watch 2025-11-12 18:00 CRASH",
        "watch 2025-11-13 SPY end unread",  #: he is told why it stays, once
        "watch 2025-11-12 18:00 lifted",
    ]


def test_the_watch_lifts_its_own_crash_halt_only_once_the_market_ends_a_day_clear(
    tmp_path: Path,
) -> None:
    root, post, after = tmp_path / "desk", Mock(side_effect=count(1)), (*CALM, 95)
    other = halt.call(root, _at("07:00"), "another part's", by="the keeper", his=False)
    _trade(tmp_path, YARDSTICK, {"10:00": 95, "16:10": 99, "16:25": 95})
    for clock in ("10:05", "16:20", "16:36"):  #: called; calm near the close; it ended a crash
        _look(tmp_path, clock, post)
    _, crash = halt.in_force(root)  #: a reading within the day lifts nothing
    _trade(tmp_path, YARDSTICK, {"08:00": 96, "15:00": 91, "16:20": 96}, THU)
    _look(tmp_path, "15:05", post, THU, after)  #: a crash again: no second halt, no more said
    _look(tmp_path, "16:36", post, THU, after)  #: its last bar has not landed: the end is unread
    assert halt.in_force(root) == (other, crash), "a second halt, or lifted on an end not read"
    _trade(tmp_path, YARDSTICK, {"16:25": "91.1"}, THU)  #: the day ended 4.1% down
    _look(tmp_path, "16:36", post, THU, after)
    assert halt.in_force(root) == (other, crash), "lifted on a day that ended a crash"
    _trade(tmp_path, YARDSTICK, {"16:25": 96}, THU)  #: restated: it ended clear
    _look(tmp_path, "16:33", post, THU, after)  #: in the closing auction the day is not over
    assert halt.in_force(root) == (other, crash) and post.call_count == 1
    _look(tmp_path, "07:00", post, FRI, (*after, 96))  #: the first look since, next morning
    (ended,) = (called for called in halt.kept(root) if called.lifted)
    assert halt.in_force(root) == (other,) and ended.at == crash.at, "another's halt lifted"
    #: lifted as of the end of the day that ended clear, whenever the look came
    assert ended.lifted is not None and ended.lifted[::2] == (_at("16:35", THU), watch.WATCH)
    assert "the crash watch: the market ended 2025-11-13 clear of a crash" in ended.lifted[1]
    assert _names(tmp_path) == ["watch 2025-11-12 10:05 CRASH", "watch 2025-11-12 10:05 lifted"]
    lifted = messenger.deliveries(root)[-1].text  #: with what still stops the desk buying
    assert "HALT LIFTED at 2025-11-13 16:35 UTC" in lifted and "HALT IN FORCE, day 3" in lifted
    #: the watch's own lift is no word of his: its day restated to a crash, and a new one
    _trade(tmp_path, YARDSTICK, {"16:25": "91.1"}, THU)
    _trade(tmp_path, YARDSTICK, {"08:00": 91}, FRI)
    _look(tmp_path, "08:05", post, FRI, (*after, 96))
    assert len(halt.in_force(root)) == 2 and _names(tmp_path)[2:] == [
        "watch 2025-11-14 08:05 CRASH"
    ]


def test_a_black_swan_is_his_alone_to_lift_and_is_read_twice_before_any_sale(
    tmp_path: Path,
) -> None:
    root, post, after = tmp_path / "desk", Mock(side_effect=count(1)), (*CALM, 99)
    hand = halt.call(root, _at("07:00"), "his word")
    _trade(tmp_path, YARDSTICK, {"09:55": 95, "10:00": 89})
    _look(tmp_path, "10:00", post)  #: a crash first, and its halt
    assert not _look(tmp_path, "10:05", post).cash, "sold on one reading"
    _, crash, swan = halt.in_force(root)  #: neither his own halt nor the crash's stands for it
    assert (swan.by, swan.his) == (watch.WATCH, True) and "BLACK SWAN" in swan.why
    assert not _look(tmp_path, "10:09", post).cash, "the same bar read again is one reading"
    _trade(tmp_path, YARDSTICK, {"10:05": 97})  #: a print the market took back
    assert not _look(tmp_path, "10:10", post).cash
    _trade(tmp_path, YARDSTICK, {"10:10": 88})  #: and one more, after a calm bar: one reading
    assert not _look(tmp_path, "10:15", post).cash, "two readings that another came between"
    _trade(tmp_path, YARDSTICK, {"10:15": 88, "16:25": 99})
    _trade(tmp_path, TRIPLE, {"10:15": 70})  #: one line's emergency in the same look
    assert _look(tmp_path, "10:20", post).cash, "its two newest bars said so: read twice"
    stale = watch.read(tmp_path / keeper.HOT, _daily(), _at("10:41"))
    assert stale.blind and not stale.cash, "sold on a market no longer heard from"
    _, once, twice, _ = messenger.deliveries(root)
    assert _names(tmp_path) == [
        "watch 2025-11-12 10:00 CRASH",
        "watch 2025-11-12 10:05 BLACK_SWAN",
        "watch 2025-11-12 10:20 BLACK_SWAN twice",
        "watch 2025-11-12 THREE EMERGENCY",
    ]
    assert "Nothing is sold on one reading" in once.text and "go flat is called" in twice.text
    assert twice.text.startswith("BLACK SWAN, READ TWICE") and "12.0% below" in twice.text
    _look(tmp_path, "16:36", post)  #: the day ended clear: the crash's is lifted, never his
    *standing, flat = halt.in_force(root)  #: go flat, called on the reading twice, is his
    assert standing == [hand, swan] and flat.by == goflat.BY and post.call_count == 5
    assert messenger.deliveries(root)[-1].text.count("HALT IN FORCE, day 1") == 3
    halt.lift(root, flat, _at("16:40"), "his word, once all is sold")
    #: next day his halt stands, and a crash is raised on its own; then a black swan, twice
    _trade(tmp_path, YARDSTICK, {"08:00": 94}, THU)
    assert not _look(tmp_path, "08:05", post, THU, after).cash
    _trade(tmp_path, YARDSTICK, {"08:05": 88, "08:10": 88}, THU)
    assert _look(tmp_path, "08:15", post, THU, after).cash
    halt.lift(root, swan, _at("08:17", THU), "his word")  #: while it reads so: called again
    _look(tmp_path, "08:18", post, THU, after)
    _, fresh, flat, again = halt.in_force(root)  #: read twice once more: go flat again
    assert (fresh.his, flat.by, again.his, again.at) == (False, goflat.BY, True, _at("08:18", THU))
    assert _names(tmp_path)[5:] == [
        "watch 2025-11-13 08:05 CRASH",
        "watch 2025-11-13 08:15 BLACK_SWAN twice",
        "watch 2025-11-13 08:18 BLACK_SWAN",
    ]
    _trade(tmp_path, YARDSTICK, {"16:25": 99}, THU)  #: the day ends clear: now his lift holds
    _look(tmp_path, "07:00", post, FRI, (*after, 99))
    halt.lift(root, halt.in_force(root)[-1], _at("07:05", FRI), "his word")
    _look(tmp_path, "07:10", post, FRI, (*after, 99))
    assert halt.in_force(root) == (
        hand,
        flat,
    ), "a halt he lifted after a clear end was called again"


def test_a_black_swan_read_twice_calls_go_flat_and_says_the_sale_is_owed(tmp_path: Path) -> None:
    root, post = tmp_path / "desk", Mock(side_effect=count(1))
    _trade(tmp_path, YARDSTICK, {"09:55": 95, "10:00": 89, "10:05": 88})
    assert not _look(tmp_path, "10:05", post).cash and goflat.called(root) is None
    assert all(_look(tmp_path, clock, post).cash for clock in ("10:10", "10:15"))
    flat = goflat.called(root)  #: called once, his alone to lift, so the step's go-flat sells
    assert flat is not None and (flat.at, flat.his) == (_at("10:10"), True)
    assert "BLACK SWAN" in flat.why and [h.by for h in halt.kept(root)].count(goflat.BY) == 1
    twice = messenger.deliveries(root)[-1]
    assert twice.name == "watch 2025-11-12 10:10 BLACK_SWAN twice" and "NOT DONE" not in twice.text
    assert "DONE: go flat is called" in twice.text and "the sale is owed" in twice.text
    halt.lift(root, flat, _at("10:16"), "his word")  #: while it reads so: called, and told, again
    _look(tmp_path, "10:20", post)
    assert _names(tmp_path)[-1] == "watch 2025-11-12 10:20 BLACK_SWAN twice"


def test_one_lines_emergency_halts_nothing_and_a_market_unread_is_told_and_never_calm(
    tmp_path: Path,
) -> None:
    root, post = tmp_path / "desk", Mock(side_effect=count(1))
    _trade(tmp_path, YARDSTICK, {"10:00": 99})
    _trade(tmp_path, TRIPLE, {"10:00": 70})
    _trade(tmp_path, ONE, {"16:40": 90})
    seen = _look(tmp_path, "10:05", post)
    assert [fall.level for fall in seen.falls] == [Level.EMERGENCY, None]
    assert list(handpark.parked(root)) == ["THREE"], "the emergency parks its line, no other"
    handpark.park(root, "ONE", "him", "his own")  #: his row stands over the watch's
    #: blind, still blind, blind into another hour, then New York alone
    for clock in ("10:31", "10:36", "11:01", "16:45"):
        _look(tmp_path, clock, post)
    _trade(tmp_path, YARDSTICK, {"08:00": 50}, THU)  #: no market halves: unread, not a black swan
    _look(tmp_path, "08:05", post, THU)
    shock, blind, _, alone, _, unbelieved = messenger.deliveries(root)
    assert _names(tmp_path) == [
        "watch 2025-11-12 THREE EMERGENCY",
        "watch 2025-11-12 10h blind",
        "watch 2025-11-12 11h blind",
        "watch 2025-11-12 ONE EMERGENCY",
        "watch 2025-11-12 end unread",  #: the day's last bar never came
        "watch 2025-11-13 08h blind",
    ]
    assert "30.0% below its last close" in shock.text and "DONE: the line" in shock.text
    assert "until a session of its own is read to have ended clear" in shock.text
    assert "an end not read releases nothing" in shock.text and "cannot" not in shock.text
    assert "THE CRASH WATCH IS BLIND" in blind.text and "since 10:05 UTC" in blind.text
    assert "ONE, on 2025-11-12, is 10.0% below" in alone.text
    assert "no fall is read from its bar of 2025-11-13 08:00" in unbelieved.text
    assert halt.kept(root) == (), "a halt called for one line, or for a market not read"
    assert list(handpark.parked(root)) == ["THREE", "ONE"], "its end unread: it stays parked"


def _parked(root: Path) -> list[list[str]]:
    """parked.csv's rows as the file holds them, head and all."""
    with (root / handpark.FILE).open(newline="", encoding="utf-8") as kept:
        return list(csv.reader(kept))


def test_an_emergency_parks_its_line_with_no_hand(tmp_path: Path) -> None:
    root, post = tmp_path / "desk", Mock(side_effect=count(1))
    root.mkdir()
    his = [handpark.HEAD, ["ONE", "him: by phone", "earnings, a: b"], ["ONE", "him", "twice"]]
    with (root / handpark.FILE).open("w", newline="", encoding="utf-8") as kept:
        csv.writer(kept).writerows(his)  #: his own rows, kept as he wrote them

    def look(clock: str, day: date) -> None:
        """A look whose daily closes are all 100 but THREE's, 70 from Wednesday's close."""
        daily = {}
        for line in (THIN, TRIPLE, YARDSTICK, ONE):
            days = venues.sessions(line.venue, day - timedelta(days=60), day)[-26:-1]
            low = {WED, THU} if line == TRIPLE else set()
            daily[line] = [Bar(on, *_flat(70 if on in low else 100)) for on in days]
        watch.look(root, tmp_path / keeper.HOT, daily, _at(clock, day), post)

    _trade(tmp_path, YARDSTICK, {"10:00": 99})
    _trade(tmp_path, TRIPLE, {"10:00": 70, "16:25": 70})  #: down 30%, and it ends the day so
    look("10:05", WED)
    *before, mine = _parked(root)
    assert before == his and mine[:2] == ["THREE", watch.WATCH]
    assert mine[2].startswith("2025-11-12 10:05 ") and "THREE, on 2025-11-12" in mine[2]
    look("10:10", WED)  #: the same day: parked once, never twice
    assert _parked(root) == [*his, mine]
    look("08:05", THU)  #: it ended its day in an emergency: the next day it stays parked
    assert _parked(root) == [*his, mine]
    _trade(tmp_path, TRIPLE, {"10:00": 70}, THU)  #: flat on Wednesday's low, its end unread
    look("08:05", FRI)
    assert _parked(root) == [*his, mine], "an end not read releases nothing"
    _trade(tmp_path, TRIPLE, {"16:25": 70}, FRI)  #: a day that ends clear of an emergency
    look("16:30", FRI)
    assert _parked(root) == [*his, mine], "its end is read only when its auction is over"
    look("16:40", FRI)
    assert _parked(root) == his, "it ended a day clear: the watch's row alone is taken back"
