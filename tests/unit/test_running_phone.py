"""A round outlives its messages: whatever his phone's door does, each trading step is done first,
the round ends well, and each message goes once when the door is back (RB-470)."""

from __future__ import annotations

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

from desk import book, command, gateway, keeper, messenger, messenger_parts, pnl, running, watch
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
    monkeypatch.setattr(running, "DOOR_SECONDS", 1.0, raising=False)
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
    for later in (MON + FIVE, MON + 2 * FIVE):  # the door is back: each once, and never again
        _step(monkeypatch, desk, later, [MADE, END])
        morning, filled, said = _told(back)
        assert morning.startswith("🌅 Morning") and "26 shares · 37.55" in filled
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
        assert _told(post).count("IITU has no stop") == 1, "dropped, or told twice"
    (evening,) = [words for words in _told(post) if words.startswith("🌙")]
    late = [n for n in notes(tmp_path) if n.what[:6] == "waited" and n.at.date() == monday.date()]
    assert f"📭 Messages today that waited for your phone: {len(late)}\n" in evening and late


def test_the_whole_command_ends_well_with_his_phone_dead_and_the_hours_profit_goes_later_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    fast_store(tmp_path / keeper.HOT, 51)
    monkeypatch.setattr(pnl, "told", Mock(return_value="the day so far"))
    at, door = MON.replace(hour=9, minute=5), Mock(side_effect=Undelivered("down"))
    monkeypatch.setattr(messenger, "telegram", lambda _env: door)
    assert _run(tmp_path, at, **KEYS) == 0 and "done." in capsys.readouterr().out
    assert door.call_count == 2, "the hour's message knocked on a door this round found shut"
    door.side_effect = count(1)
    for later in (at + FIVE, at + 2 * FIVE):
        assert _run(tmp_path, later, **KEYS) == 0
    told = [call.args[0] for call in door.call_args_list[2:]]
    assert sum(words.startswith("the day so far") for words in told) == 1
    assert len(told) == len(set(told)) and any(words.startswith("🌅") for words in told)
    # a door shut at the hour's own message alone fails nothing either
    door.side_effect = Undelivered("down")
    desk = command._desk(tmp_path / "desk", door, tmp_path)
    command.hourly(desk, at + timedelta(hours=1))


def test_a_door_is_held_to_the_rounds_seconds_and_its_own_errors_stay_its_own() -> None:
    free, patience = Event(), messenger_parts.Patience(0.2)
    assert patience(lambda text: len(text))("four") == 4
    with pytest.raises(KeyError):
        patience(Mock(side_effect=KeyError("a real fault")))("x")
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
