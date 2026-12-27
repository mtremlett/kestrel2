"""The lines parked live, back by themselves; the lines staler than a session; the receipt."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, keeper, keeper_live, keeper_receipt, live, venues
from desk.bars import Five, Source
from desk.lines import Line
from desk.store import Bar

NOW, LINES = datetime(2026, 11, 16, 10, tzinfo=UTC), [Line(s, "LSE", "GBP", 1) for s in "ABCD"]


def _bar(minutes: int, price: int) -> Five:
    p = Decimal(price)
    return Five(NOW - timedelta(minutes=minutes), p, p, p, p, 1)


def test_a_late_missing_or_out_of_line_line_is_parked_and_comes_back(tmp_path: Path) -> None:
    hot, (clean, late, jump, none) = tmp_path / keeper.HOT, LINES
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(clean, [_bar(10, 100), _bar(5, 100)])
        kept.five(late, [_bar(30, 100), _bar(20, 100)])
        kept.five(jump, [_bar(10, 100), _bar(5, 200)])
    parked = keeper.parked_live(hot, LINES, NOW)
    assert set(parked) == {"B", "C", "D"} and "moved" in parked["C"]
    assert keeper.parked_live(hot, LINES, NOW - timedelta(minutes=115)) == {}  # just opened
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(late, [_bar(5, 100)])
    assert "B" not in keeper.parked_live(hot, LINES, NOW) and none.symbol in parked


def test_a_line_whose_newest_bar_ended_ten_minutes_ago_is_never_parked_as_late(
    tmp_path: Path,
) -> None:
    hot, (recent, old, _, _) = tmp_path / keeper.HOT, LINES
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(recent, [_bar(20, 100), _bar(15, 100)])  # the newest started 15, ended 10 ago
        kept.five(old, [_bar(30, 100), _bar(25, 100)])  # the newest ended 20 minutes ago
    assert set(keeper.parked_live(hot, [recent, old], NOW)) == {"B"}


def test_a_traded_line_whose_five_minute_feed_runs_twelve_minutes_late_is_named_late_never_green(
    tmp_path: Path,
) -> None:
    """22 Dec: bars came 10 to 14 minutes late and read as well; green under 7 (row 614)."""
    hot, (_, slow, *_) = tmp_path / keeper.HOT, LINES
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(slow, [_bar(15, 100)])  # ends 10 minutes before NOW
    six = keeper.watch(hot, [slow], NOW - timedelta(minutes=4))  # 6 minutes behind: green
    assert six["B"].startswith("green") and "6 minutes" in six["B"], six
    assert keeper.watch(hot, [slow], NOW - timedelta(minutes=115)) == {}  # London just opened


def test_a_line_three_five_minute_bars_behind_is_named_blind_and_a_slower_one_late(
    tmp_path: Path,
) -> None:
    """RB-887: LATE, MISSING and BLIND are three names; a feed three bars behind is BLIND."""
    hot, (timely, slow, stopped, none) = tmp_path / keeper.HOT, LINES
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(timely, [_bar(5, 100)])  # ends at NOW
        kept.five(slow, [_bar(15, 100)])  # ends 10 minutes before NOW
        kept.five(stopped, [_bar(25, 100)])  # ends 20 minutes before NOW
    told = keeper.watch(hot, [timely, slow, stopped, none], NOW + timedelta(minutes=2))
    assert told["A"].startswith("green") and "2 minutes" in told["A"], told
    assert told["B"].startswith("LATE") and "12 minutes" in told["B"], told
    assert told["C"].startswith("BLIND") and "22 minutes" in told["C"], told
    assert told["D"].startswith("MISSING") and "minutes" not in told["D"], told
    edge = keeper.watch(hot, [slow], NOW + timedelta(minutes=4))
    assert edge["B"].startswith("LATE") and "14 minutes" in edge["B"], edge
    past = keeper.watch(hot, [slow], NOW + timedelta(minutes=5))
    assert past["B"].startswith("BLIND") and "15 minutes" in past["B"], past
    venue = keeper.watch(hot, [slow, stopped], NOW + timedelta(minutes=2))
    assert "login" in venue["LSE"], venue
    said = [
        words
        for minute in range(1, 31)
        for words in keeper.alarms(hot, [slow], NOW + timedelta(minutes=minute))
    ]
    assert len(said) == 1 and "B" in said[0], said


def test_a_venue_whose_every_line_runs_late_is_named_once_with_the_market_data_login_first(
    tmp_path: Path,
) -> None:
    """22 Dec 08:43 to 12:53: every London line's five-minute bars came late until the shared
    market data was set back to the right login. A whole venue late is one finding, its first
    cause named; one timely line among them is not."""
    hot, (a, b, c, d) = tmp_path / keeper.HOT, LINES
    with bars.writing(hot, Source.IBKR) as kept:
        for line in (a, b, c):
            kept.five(line, [_bar(15, 100), _bar(10, 100)])
        kept.five(d, [_bar(5, 100), _bar(0, 100)])
    later = NOW + timedelta(minutes=7)
    told = keeper.watch(hot, [a, b, c], later)
    assert told["LSE"].startswith("LATE"), told
    assert "market data" in told["LSE"] and "login" in told["LSE"], told
    assert told["A"].startswith("LATE"), told
    mixed = keeper.watch(hot, [a, b, c, d], later)
    assert "LSE" not in mixed and mixed["D"].startswith("green"), mixed


def test_a_line_staler_than_a_session_is_a_miss_and_each_call_leaves_a_dated_receipt(
    tmp_path: Path,
) -> None:
    hot, (fresh, old, *_) = tmp_path / keeper.HOT, LINES
    one = Decimal(1)
    with bars.writing(hot) as kept:
        for line, last in ((fresh, date(2026, 11, 13)), (old, date(2026, 11, 12))):
            kept.daily(line, [Bar(last, one, one, one, one, 1)])
    told = keeper.stale(hot, LINES, NOW)  # Monday morning: Friday's close is the one owed
    assert [t.split(":")[0] for t in told] == ["B", "C", "D"] and "None" in told[1]
    keeper_receipt.write(tmp_path, NOW, ["done"], [], {})
    keeper_receipt.write(tmp_path, NOW, [], ["missed"], {})
    day = tmp_path / keeper_receipt.RECEIPTS / "2026-11-16.jsonl"
    assert [json.loads(line)["missed"] for line in day.read_text("utf-8").splitlines()] == [
        [],
        ["missed"],
    ]


def test_a_receipt_says_each_newest_bar_that_arrived_once_and_survives_a_kill(
    tmp_path: Path,
) -> None:
    """DQ-10, DQ-12: a bar's source and arrival; a restart drill between line and record."""
    hot, line, receipt = tmp_path / keeper.HOT, LINES[0], keeper_receipt
    one = Decimal(1)
    with bars.writing(hot, Source.IBKR) as kept:
        kept.daily(line, [Bar(date(2026, 11, 13), one, one, one, one, 1)])
    held = receipt.newest(hot, LINES)
    assert held == {"LSE:A daily": f"{date(2026, 11, 13).toordinal()} IBKR paper"}
    assert receipt.write(tmp_path, NOW, [], [], held) == held  # first sight: arrived
    assert receipt.write(tmp_path, NOW, [], [], held) == {}  # seen: not again
    day = tmp_path / receipt.RECEIPTS / "2026-11-16.jsonl"
    with day.open("a", encoding="utf-8") as out:
        out.write('{"at": "torn')  # a kill in the middle of a line
    assert receipt.write(tmp_path, NOW, [], [], held) == {}  # a torn line is skipped, none lost
    rows = day.read_text("utf-8").splitlines()
    assert len(rows) == 4 and "torn" in rows[2]
    with day.open("w", encoding="utf-8") as out:  # the whole last line killed away
        out.write("")
    assert receipt.write(tmp_path, NOW, [], [], held) == held  # said again, never lost


def test_a_session_no_daily_source_holds_is_bridged_from_the_five_minute_bars_held(
    tmp_path: Path,
) -> None:
    """3LGO: the archive lacks Friday, and the store holds that day's five-minute bars."""
    line, friday, now = LINES[0], date(2026, 11, 13), NOW.replace(hour=6)
    days = venues.sessions("LSE", date(2026, 8, 3), friday - timedelta(1))
    flat = tuple(
        Bar(d, p, p + 1, p - 1, p, 9 + n) for n, d in enumerate(days) if (p := Decimal(100 + n % 5))
    )
    o, h, low, c = map(Decimal, (101, 103, 100, 102))
    with bars.writing(tmp_path / keeper.HOT) as round_:
        round_.five(line, [Five(datetime(2026, 11, 13, 10, tzinfo=UTC), o, h, low, c, 7)])
    kept = keeper.keep(tmp_path, now, (line,), lambda *_: flat, lambda *_: (), lambda: 0.0)
    assert kept[1] == [] and keeper.saved(tmp_path, now.date(), [line])[0][line][-1] == Bar(
        friday, o, h, low, c, 7
    )


def test_a_line_whose_feed_runs_late_is_parked_as_feed_late_naming_its_delay_never_as_no_bar(
    tmp_path: Path,
) -> None:
    """22 Dec from 08:43: London's bars came 10 to 14 minutes late in every round, and a line
    the store held bars of that session read the same as one it held none of (root-blocker
    rows 600 and 614: LATE, MISSING and BLIND are three names)."""
    late, none = (Line(s, "LSE", "GBP", 1) for s in "AB")
    hot = tmp_path / keeper.HOT
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(late, [_bar(30, 100), _bar(25, 100)])  # the newest ended 20 minutes ago
    parked = keeper.parked_live(hot, [late, none], NOW)
    assert parked["A"].startswith("feed late") and "20 minutes" in parked["A"], parked
    assert "no ended bar" in parked["B"] and "late" not in parked["B"], parked


def test_every_london_line_late_together_names_the_whole_feed_delayed_and_its_login_cause(
    tmp_path: Path,
) -> None:
    """22 Dec from 08:43 every London line came 10 to 14 minutes late: a delayed feed, cured at
    12:53 by the login that holds the subscriptions (root-blocker rows 600 and 622)."""
    now = datetime(2026, 11, 16, 10, tzinfo=UTC)
    first, second = Line("LA", "LSE", "GBP", 1), Line("LB", "LSE", "GBP", 1)
    one = Decimal(1)

    def bar(ended_ago: int) -> Five:
        return Five(now - timedelta(minutes=ended_ago + 5), one, one, one, one, 1)

    hot = tmp_path / keeper.HOT
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(first, [bar(15), bar(10)])
        kept.five(second, [bar(15), bar(10)])
    told = keeper.watch(hot, [first, second], now)
    assert told["LA"].startswith("LATE") and told["LB"].startswith("LATE"), told
    whole = told.get("LSE", "")
    assert whole.startswith("LATE"), told
    assert "shared market data" in whole and "162" in whole, whole
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(first, [bar(5)])
    assert "LSE" not in keeper.watch(hot, [first, second], now), "one line on time is no delay"


def test_a_feed_stopped_ten_minutes_is_one_stale_alarm_and_one_well_and_a_shut_market_none(
    tmp_path: Path,
) -> None:
    """RB-887: a planted feed that stops for ten minutes gives one alarm, not ten; one message
    when it is well again; a shut market gives none."""
    hot, line = tmp_path / keeper.HOT, Line("FEEDX", "LSE", "GBP", 1)
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(line, [_bar(10, 100), _bar(5, 100)])  # the newest ends at NOW
    said = [
        told
        for minute in range(1, 18)
        for told in keeper.alarms(hot, [line], NOW + timedelta(minutes=minute))
    ]
    assert len(said) == 1 and "FEEDX" in said[0], said
    with bars.writing(hot, Source.IBKR) as kept:
        kept.five(line, [_bar(-15, 100)])  # ends at NOW + 20 minutes
    well = keeper.alarms(hot, [line], NOW + timedelta(minutes=21))
    assert len(well) == 1 and "FEEDX" in well[0] and well != said, well
    assert keeper.alarms(hot, [line], NOW + timedelta(minutes=22)) == []
    saturday = datetime(2026, 11, 14, 10, tzinfo=UTC)
    shut = [
        told
        for minute in range(20)
        for told in keeper.alarms(hot, [line], saturday + timedelta(minutes=minute))
    ]
    assert shut == []


def test_the_minute_run_says_each_traded_lines_age_and_a_stopped_feed_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """RB-986: the one-minute run says each traded line's age and a stale feed once, not the
    five-minute plain run alone; the round's own words stay first, a shut market adds nothing."""
    line = Line("FEEDM", "LSE", "GBP", 1)
    with bars.writing(tmp_path / keeper.HOT, Source.IBKR) as kept:
        kept.five(line, [_bar(10, 100), _bar(5, 100)])  # the newest ends Mon 16 Nov 10:00
    monkeypatch.setattr(keeper, "TRADED", (line,))
    monkeypatch.setattr(keeper, "POLLED_LINES", (line,))  # the receipt reads this line alone
    monkeypatch.setattr(live, "minutes", lambda *_, **__: None)
    round_ = "live: one-minute bars asked for 1 lines, 0 stale"
    monkeypatch.setattr(keeper_live, "minute_round", lambda *_: (round_, []))
    runs: dict[int, list[str]] = {}
    for minute in range(1, 18):
        assert keeper.main(tmp_path, NOW + timedelta(minutes=minute), ["--live"]) == 0
        runs[minute] = capsys.readouterr().out.splitlines()
        assert runs[minute][0] == round_, runs[minute]
        assert any("FEEDM" in words for words in runs[minute][1:]), (minute, runs[minute])
    assert "green" in " ".join(runs[6][1:]) and "LATE" in " ".join(runs[7][1:]), runs
    assert "BLIND" in " ".join(runs[15][1:]), runs[15]
    gone = [w for said in runs.values() for w in said if "FEEDM feed has gone stale" in w]
    assert len(gone) == 1, runs
    assert keeper.alarms(tmp_path / keeper.HOT, [line], NOW + timedelta(minutes=17)) == []
    saturday = datetime(2026, 11, 14, 10, 7, tzinfo=UTC)
    assert keeper.main(tmp_path, saturday, ["--live"]) == 0
    assert capsys.readouterr().out.splitlines() == [round_]
