"""A round outlives its messages: whatever his phone's door does, each trading step is done first,
the round ends well, and each message goes once when the door is back (RB-470)."""

from __future__ import annotations

import csv
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from itertools import count
from pathlib import Path
from threading import Event
from unittest.mock import Mock

import pytest
import test_placing as tp
from test_command import KEYS, _run, _world
from test_paper import Said
from test_reports import END
from test_running import ASKED, DIP, ENDED, FILL, MADE, MON, UNDER, _desk, _step, _told, fast_store

from desk import (
    bar_rounds,
    book,
    command,
    conformance_tape,
    gateway,
    keeper,
    messenger,
    messenger_parts,
    pnl,
    running,
    running_say,
    watch,
)
from desk.messenger import Undelivered
from desk.running_notes import _note, notes

FIVE = timedelta(minutes=5)
HANG = 6.0  #: seconds a hanging door holds whoever knocks, unless the test lets it go
READY = gateway.Known(gateway.State.READY, "ready")


def _hanging(free: Event, ended: list[str] | None = None) -> Callable[[str], int]:
    def post(_text: str) -> int:
        free.wait(HANG)  # clock: a bound that only ends a hang
        if ended is not None:
            ended.append("held to its end")
        raise Undelivered("the hung call ended")

    return post


@pytest.mark.parametrize("kind", ["dead", "refusing", "hanging"])
def test_every_trading_step_is_done_whatever_his_phone_does_and_each_message_goes_once(
    kind: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(running_say, "DOOR_SECONDS", 1.0)
    desk, back = _desk(tmp_path, IITU=DIP, AAPL=DIP, SMGB=DIP)
    free, ended = Event(), list[str]()
    door = {
        "dead": Mock(side_effect=Undelivered("no answer the desk can read")),
        "refusing": Mock(side_effect=Undelivered("refused, 429: too many requests")),
        "hanging": Mock(side_effect=_hanging(free, ended)),
    }[kind]
    none: Said = [END]
    asks: list[Said] = [tp.EMPTY, [("102",)], none]
    place: list[Said] = [[], tp.EMPTY, tp.FILLING, UNDER, ENDED, [MADE, END], UNDER, [MADE, END]]
    stop: list[Said] = [UNDER, UNDER, tp.RESTS, [tp.ENDED_42], UNDER]
    answers = [none, tp.EMPTY, none, *asks, none, *asks[:1] * 2, *place, *stop]
    sent = _step(monkeypatch, replace(desk, post=door), MON, *answers)  # it ends well
    assert not ended, "a hung message held the round"
    # the ledger, the check, the buy with its stop, its fill booked and its stop moved
    assert sent[10:12] == [tp.ACCOUNT, sent[11]] and b"3240.00" in sent[11]
    assert b"3379.00" in sent[-2] and sent[-1] == tp.CANCEL_42
    assert sent[3 : 3 + len(ASKED)] == [*ASKED] and book.fills(tmp_path) == (FILL,)
    # a door shut twice, or hung once, is knocked on no more; what waits is named on the record
    assert door.call_count == (1 if kind == "hanging" else 2)
    assert not messenger.deliveries(tmp_path)
    orders, *waits = notes(tmp_path)
    assert orders.what == "orders LSE" and "26 shares done" in orders.words
    assert {n.what for n in waits} >= {
        "waited morning 2026-11-16",
        f"waited orders LSE {MON:%F %T}",
    }
    free.set()
    hour = timedelta(hours=1)
    for later in (MON + FIVE, MON + 2 * FIVE, MON + hour, MON + hour + FIVE):
        _step(monkeypatch, desk, later, [MADE, END])  # the door is back: each once
        told = _told(back)
        if kind == "hanging":  # the morning's call was cut: it may have arrived, so it waits
            assert len(told) == 2 + (later >= MON + hour), "sent again within the hour"
            told = [
                *(w.removeprefix("🔁 Repeat, it may have reached you at 09:05: ") for w in told)
            ]
            told = [*told[2:], *told[:2]] if len(told) == 3 else ["✅ Desk", *told]
        morning, filled, said = told
        assert morning.startswith(("✅ Desk", "⛔ Desk")) and "26 shares · 37.55" in filled
        assert said == orders.words


def test_the_crash_watchs_word_goes_after_the_trading_and_a_lift_not_taken_is_told_later_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, post = _desk(tmp_path)
    name, order = "watch 2026-11-13 16:00 lifted", list[str]()
    seen = watch.Look(MON, (), {}, owed={name: "the halt is lifted"})
    look = Mock(side_effect=[seen, watch.Look(MON, (), {}), watch.Look(MON, (), {})])
    monkeypatch.setattr(watch, "look", look)
    monkeypatch.setattr(gateway, "known", Mock(return_value=READY))
    monkeypatch.setattr(running, "_work", lambda *_: order.append("trading"))

    def shut(text: str) -> int:
        order.append(text)
        raise Undelivered("down")

    running.step(replace(desk, post=shut), MON)
    assert order[:2] == ["trading", "the halt is lifted"] and look.call_args.args[4] is None
    for later in (MON + FIVE, MON + 2 * FIVE):  # the look owes it no more: the record does
        running.step(desk, later)
        assert _told(post).count("the halt is lifted") == 1


def test_an_alarm_not_taken_on_friday_is_told_on_monday_and_the_evening_counts_what_waited(
    tmp_path: Path,
) -> None:
    desk, post = _desk(tmp_path)
    friday, monday = (datetime(2026, 11, d, 20, 50, tzinfo=UTC) for d in (13, 16))
    _note(tmp_path, friday, "unclean", "IITU has no stop")
    running._say(replace(desk, post=Mock(side_effect=Undelivered("down"))), friday, READY)
    assert not messenger.deliveries(tmp_path)
    running._say(replace(desk, post=Mock(side_effect=Undelivered("down"))), monday, READY)
    for minutes in (20, 25):
        running._say(desk, monday + timedelta(minutes=minutes), READY)
        line = "📭 1 older message was never delivered, from Fri 13 Nov: see the record"
        assert _told(post).count(line) == 1, "dropped, or told twice"
    (evening,) = [words for words in _told(post) if words.startswith("🌙")]
    late = [n for n in notes(tmp_path) if n.what[:6] == "waited" and n.at.date() == monday.date()]
    assert f"📭 Messages today that waited for your phone: {len(late)}\n" in evening and late


def test_a_week_of_alarms_never_taken_goes_as_one_line_and_todays_go_in_full(
    tmp_path: Path,
) -> None:
    desk, post = _desk(tmp_path)
    for back in range(7, 0, -1):  # a week's record: each day a note and the watch's word, untaken
        at = MON - timedelta(days=back)
        _note(tmp_path, at, "unclean", f"the book differs, {back} days ago")
        messenger.ask(tmp_path, at, {f"unclean {at:%F %T}": "old", f"watch {at:%F} blind": "old"})
    _note(tmp_path, MON, "unclean", "the book differs today")
    seen = {f"watch {MON:%F} blind": "blind today"}
    for later in (MON, MON + FIVE, MON + timedelta(days=1)):
        running._say(desk, later, READY, seen if later == MON else None)
        told = [words for words in _told(post) if words[0] not in "✅⛔🚨"]
        line = "📭 14 older messages were never delivered, from Mon 09 Nov: see the record"
        assert told == ["blind today", line, "the book differs today"]


def test_a_cut_alarm_repeats_at_once_saying_so_and_a_cut_plain_message_waits_an_hour(
    tmp_path: Path,
) -> None:
    free, post = Event(), Mock(side_effect=count(1))
    for name in ("unclean x", "orders LSE x"):
        with pytest.raises(messenger_parts.Unsure, match="may have arrived"):
            hung = messenger_parts.Patience(0.1)(_hanging(free))
            messenger.send(tmp_path, MON, name, name, hung)
    free.set()
    assert all(asked.cut == MON for asked in messenger.waiting(tmp_path))
    soon, repeat = MON + FIVE, "🔁 Repeat, it may have reached you at 09:05: "
    messenger.send(tmp_path, soon, "unclean x", "no stop", post, alarm=True)
    with pytest.raises(messenger_parts.Unsure, match="not sent again"):
        messenger.send(tmp_path, soon, "orders LSE x", "orders", post)
    assert _told(post) == [f"{repeat}no stop"]
    for later in (MON + timedelta(hours=1), MON + timedelta(hours=2)):
        messenger.send(tmp_path, later, "orders LSE x", "orders", post)
        assert _told(post) == [f"{repeat}no stop", f"{repeat}orders"]


def test_the_whole_command_ends_well_with_his_phone_dead_and_the_hours_profit_goes_later_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    fast_store(tmp_path / keeper.HOT, 51)
    monkeypatch.setattr(pnl, "told", Mock(return_value="the day so far"))
    at, door = MON.replace(hour=9, minute=5), Mock(side_effect=Undelivered("down"))
    monkeypatch.setattr(messenger, "telegram", lambda _env: door)
    assert _run(tmp_path, at, **KEYS) == 0 and "done." in capsys.readouterr().out
    assert door.call_count == 3  # shut twice, and the hour's own try
    door.side_effect = count(1)
    for later in (at + FIVE, at + 2 * FIVE):
        assert _run(tmp_path, later, **KEYS) == 0
    told = [call.args[0] for call in door.call_args_list[3:]]
    assert sum(words.startswith("the day so far") for words in told) == 1
    assert len(told) == len(set(told)) and any(
        words.startswith(("✅ Desk", "⛔ Desk")) for words in told
    )
    # a door shut at the hour's own message alone fails nothing either
    door.side_effect = Undelivered("down")
    desk = command._desk(tmp_path / "desk", door, tmp_path)
    command.hourly(desk, at + timedelta(hours=1))


def test_a_door_is_held_to_the_rounds_seconds_and_its_own_errors_stay_its_own() -> None:
    free, patience = Event(), messenger_parts.Patience(60)  # a busy PC eats no short round
    assert patience(lambda text: len(text))("four") == 4
    with pytest.raises(KeyError):
        patience(Mock(side_effect=KeyError("a real fault")))("x")
    patience = messenger_parts.Patience(0.2)
    with pytest.raises(Undelivered, match="given 0.2 s a round, did not end"):
        patience(_hanging(free))("x")
    never = Mock()
    with pytest.raises(Undelivered, match="not tried"):
        patience(never)("x")
    never.assert_not_called()
    free.set()


def test_a_telegram_that_hangs_is_a_strike_and_an_email_that_hangs_holds_back_no_telegram(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    free, mail = Event(), Mock()
    for _ in range(messenger.DOWN):
        hung = messenger.with_mail(tmp_path, MON, _hanging(free), mail)
        with pytest.raises(Undelivered):
            messenger_parts.Patience(0.3)(hung)("a")
    monkeypatch.setattr(messenger, "MAIL_SECONDS", 0.2)
    slow = Mock(side_effect=lambda *_: free.wait(HANG))  # clock: ends a hang
    assert messenger.with_mail(tmp_path, MON, Mock(return_value=7), slow)("b") == 7
    assert slow.called and not mail.called
    free.set()


def test_an_alarm_refused_in_the_very_step_that_told_of_older_ones_is_told_the_next_day(
    tmp_path: Path,
) -> None:
    desk, post = _desk(tmp_path)
    messenger.ask(tmp_path, MON - timedelta(days=1), {"watch old": "old"})
    messenger.ask(tmp_path, MON, {"watch new": "new"})  # refused at the moment the line was taken
    messenger.send(tmp_path, MON, f"older {MON:%F}", "1 older message", Mock(return_value=1))
    running._say(desk, MON + timedelta(days=1), READY)
    line = "📭 1 older message was never delivered, from Mon 16 Nov: see the record"
    assert _told(post).count(line) == 1, "an alarm was lost"


def test_a_message_held_since_its_call_was_cut_never_holds_back_the_hours_profit(
    tmp_path: Path,
) -> None:
    post, words = Mock(side_effect=count(1)), Mock(return_value="the profit")
    with pytest.raises(messenger_parts.Unsure):
        cut = Mock(side_effect=messenger_parts.Unsure("may have arrived"))
        messenger.send(tmp_path, MON, "orders LSE x", "orders", cut)
    messenger.hourly(tmp_path, MON, words, post)  # the door hung in this very round: not tried
    post.assert_not_called()
    messenger.ask(tmp_path, MON + FIVE, {"orders LSE x": "orders"})  # as each step asks again
    messenger.hourly(tmp_path, MON + FIVE, words, post)
    assert _told(post) == ["the profit"]


@pytest.mark.parametrize(
    "broken", ["not the record\n", f"at,what,words\n{'x' * 200_000}\n"], ids=["torn", "too long"]
)
def test_a_note_record_that_cannot_be_read_holds_back_no_word_of_the_crash_watch(
    broken: str, tmp_path: Path
) -> None:
    desk, post = _desk(tmp_path)
    (tmp_path / "running.csv").write_text(broken, encoding="utf-8")
    messenger.ask(tmp_path, MON - timedelta(days=1), {"unclean x": "old", "watch old": "old"})
    with pytest.raises((ValueError, csv.Error), match="not the record|field larger"):
        running._say(desk, MON, READY, {"watch now": "a crash"})
    told = _told(post)
    assert told[0] == "a crash" and any(words.startswith(("✅ Desk", "⛔ Desk")) for words in told)
    assert not any("older" in words for words in told), "a line that missed the unread notes"


@pytest.mark.parametrize("hung", [False, True])
def test_an_hours_profit_his_phone_never_took_is_noted_counted_and_said_in_the_next_he_gets(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, hung: bool
) -> None:
    """The next hour's figure replaces a lost one, so the lost one is said, never dropped: in the
    next hour's message, once; the last hour of a day in the evening message."""
    desk, post = _desk(tmp_path)
    monkeypatch.setattr(pnl, "told", Mock(return_value="the day so far"))
    monkeypatch.setattr(conformance_tape, "told", lambda *_: "")
    monkeypatch.setattr(bar_rounds, "zoo_hour", lambda *_, **__: "")
    monkeypatch.setattr(pnl, "spans_told", lambda *_: "")
    monkeypatch.setattr(gateway, "known", Mock(return_value=READY))
    dead = replace(desk, post=Mock(side_effect=Undelivered("refused, 403: blocked")))
    hour = timedelta(hours=1)
    if hung:  # the door hung on another message of this very round: the hour's is not tried
        cut = Mock(side_effect=messenger_parts.Unsure("may have arrived"))
        with pytest.raises(messenger_parts.Unsure):
            messenger.send(tmp_path, MON, "orders LSE x", "orders", cut)
    for at in (MON, MON + FIVE, MON + hour):
        command.hourly(dead, at)  # and nothing is raised: a sound round never fails for it
    waits = [n.what for n in notes(tmp_path) if n.what.startswith("waited pnl")]
    assert waits == ["waited pnl 2026-11-16 09", "waited pnl 2026-11-16 10"], "lost unsaid"
    for at in (MON + 2 * hour, MON + 3 * hour):
        command.hourly(desk, at)
    lost = "📭 Profit messages your phone never confirmed: 09:00, 10:00 UK\n"
    assert _told(post) == [f"{lost}the day so far", "the day so far"]
    command.hourly(dead, MON.replace(hour=20, minute=50))
    running._say(desk, MON.replace(hour=21, minute=6), READY)
    (evening,) = [words for words in _told(post) if words.startswith("🌙")]
    assert "📭 Profit messages your phone never confirmed: 20:00 UK\n" in evening
    assert f"📭 Messages today that waited for your phone: {3 + hung}\n" in evening
    command.hourly(desk, MON + timedelta(days=1))
    assert _told(post)[-1] == "the day so far", "told lost twice"


def test_a_hanging_phone_never_costs_the_summary_email_and_a_refused_one_is_noted(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(running_say, "DOOR_SECONDS", 0.2)
    desk, free, mail = _desk(tmp_path)[0], Event(), Mock()
    evening = MON.replace(hour=21, minute=6)
    refused = Mock(side_effect=Undelivered("the server refused it"))
    for _ in range(2):
        running._say(replace(desk, post=_hanging(free), mail=refused), evening, READY)
    waits = [n for n in notes(tmp_path) if n.what == "waited summary"]
    assert len(waits) == 1 and "the server refused it" in waits[0].words
    running._say(replace(desk, post=_hanging(free), mail=mail), evening + FIVE, READY)
    free.set()
    assert mail.call_count == 1 and "summary evening 2026-11-16" in mail.call_args.args[0]
