"""The desk's one voice: each message asked on the delivery record, then through the one door
once; the morning and the evening message of a trading day, in his waking hours; his weekly
login's reminder; and the alarm when a daily message is not delivered by its hour."""

from __future__ import annotations

import io
import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal
from email.message import Message
from functools import partial
from http.client import IncompleteRead
from pathlib import Path
from typing import Any
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError

import pytest

from desk import book, clearance, day, gateway, halt, messenger, venues
from desk.book import Switch
from desk.broker import Fill
from desk.clearance import Check
from desk.gateway import Known, State
from desk.lines import LINES
from desk.messenger import Delivery, Undelivered
from desk.messenger_parts import Daily
from desk.orders import Charges

KEY = "123456:AAH-his_key"
ENV = {"TELEGRAM_BOT_TOKEN": f" {KEY}\n", "TELEGRAM_CHAT_ID": "42"}
URL = f"https://api.telegram.org/bot{KEY}/sendMessage"
ECHO = b"/bot123456%3AAAH-his_key/x"  #: the address as a page of the far end's might echo it
YES = '{"ok": true, "result": {"message_id": %s}}'  #: Telegram's yes, with its number
NO, LOST = "an answer the desk cannot read", "no answer the desk can read (%s)"
JUNK, PAD = LOST % "Expecting value: line 1 column %s", Mock(encode=Mock(return_value=b" " * 70000))
STALLED = Mock(read=Mock(side_effect=TimeoutError("it stalled")))
MON = datetime(2026, 11, 16, 8, tzinfo=UTC)  #: a Monday both venues trade; a UK clock is UTC
HALF, NINE, NAIVE = MON.replace(minute=30), MON.replace(hour=21, minute=5), MON.replace(tzinfo=None)
PARIS = datetime(2026, 11, 14, 12, tzinfo=timezone(timedelta(hours=1)))  #: a Saturday, on no UTC
CAP = Decimal(10_000)
READY = Known(State.READY, gateway.ANSWERED)
GONE = gateway.known(MON, Mock(side_effect=ConnectionRefusedError))  #: his to look at
ROUND_GAP = "⏱️ Longest gap between rounds: not known, no round kept\n"
OFF = "🔌 Kill: off · halts: none"
NOTHING = "📒 Held: nothing\n📅 No day on the desk's record yet"
STOPPED = "⛔ NOT ready: the desk would send NO order today"
SILENT = (
    "🚨 DESK SILENT\n{} message, {}: owed by {} UK, not on the delivery record at {}\n"
    "The watcher is checking the desk's supervisor and will start it through its task"
)


def _at(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def _posts() -> Mock:
    return Mock(side_effect=range(1, 99))  #: a door that takes everything, numbering as it goes


def _refused(code: int, body: bytes) -> HTTPError:
    return HTTPError(URL, code, "", Message(), io.BytesIO(body))


def _keep(root: Path, *days: tuple[str | None, str, tuple[str, ...]]) -> None:
    """A record for each day from Wednesday 11 November: its profit, the market's, what differs."""
    costs, none = Charges(*map(Decimal, ("1001.25", ".5", "0", "0", ".25"))), Decimal(0)
    kept = [
        day.Record(date(2026, 11, 11 + n), Decimal(p) if p else None, costs, Decimal(m), d, none, 0)
        for n, (p, m, d) in enumerate(days)
    ]
    book._write(root / day.RECORDS, [day.HEADER, *map(day._row, kept)])


def test_a_message_is_delivered_once_and_kept_with_telegrams_number(tmp_path: Path) -> None:
    post, words = _posts(), 'Good morning.\nTwo lines, one "quoted", for £5.'
    first = messenger.send(tmp_path, MON, "morning 2026-11-16", words, post)
    assert first == Delivery(MON, "morning 2026-11-16", 1, words)
    assert messenger.send(tmp_path, HALF, first.name, "other words", post) == first
    fits, long = (messenger.send(tmp_path, HALF, f"{n}", "x" * n, post) for n in (4096, 4097))
    assert messenger.deliveries(tmp_path) == (first, fits, long) and long.text == "x" * 4097
    said, whole, cut = (call.args[0] for call in post.call_args_list)  # the door, asked thrice
    assert (said, whole) == (words, "x" * 4096) and len(cut) == 4096 and cut.startswith("x" * 4000)
    assert cut.endswith(" ... (cut short here: the whole of it is on the desk's delivery record)")


def test_a_message_the_door_did_not_take_stays_asked_and_goes_next_time(tmp_path: Path) -> None:
    post = Mock(side_effect=[Undelivered("no network"), 5])
    with pytest.raises(Undelivered, match="no network"):
        messenger.send(tmp_path, MON, "a", "words", post)
    assert messenger.deliveries(tmp_path) == ()  # asked, and not delivered
    taken = Delivery(HALF, "a", 5, "newer")
    assert messenger.send(tmp_path, HALF, "a", "newer", post) == taken
    for at, name, text in ((NAIVE, "b", "w"), (PARIS, "b", "w"), (MON, " ", "w"), (MON, "b", "")):
        with pytest.raises(ValueError, match="no UTC time, name or words"):
            messenger.send(tmp_path, at, name, text or "\n", post)
    assert post.call_count == 2  # each refused before the door: nothing half-said to him
    pytest.raises(ValueError, Delivery, NAIVE, "a", 1, "words")  # nor read back from a record
    for odd in (True, 0, 2**63, "7", None):  # a door's answer that is no number is never kept
        with pytest.raises(ValueError, match="'odd': .* is not Telegram's number"):
            messenger.send(tmp_path, MON, "odd", "words", Mock(return_value=odd))
    assert messenger.deliveries(tmp_path) == (taken,)
    for ask in (messenger.watch, messenger.remind):  # a wrong clock is refused at the first asking
        with pytest.raises(ValueError, match="no UTC time"):
            ask(tmp_path, PARIS, post)


def test_no_word_goes_unless_the_record_can_be_written(tmp_path: Path) -> None:
    post = _posts()
    watch = partial(messenger.watch, tmp_path, HALF, post)

    def door(_text: str) -> int:  # the watch speaks while the desk is at the door
        return messenger.send(tmp_path, MON, "the watch's", "words", post).number + 8

    messenger.send(tmp_path, MON, "the desk's", "words", door)
    assert [done.number for done in messenger.deliveries(tmp_path)] == [9, 1]  # both are kept
    held = closing(sqlite3.connect(tmp_path / "messages.db"))
    with patch.object(messenger, "WAIT", 0.05), held as other:
        other.execute("BEGIN EXCLUSIVE")  # the record held by another: it cannot be written
        for ask in (lambda: messenger.send(tmp_path, MON, "new", "words", post), watch):
            with pytest.raises(sqlite3.OperationalError, match="locked"):
                ask()
    assert post.call_count == 1 and len(watch()) == 1  # and once it can be, the alarm is told


def _network(monkeypatch: pytest.MonkeyPatch, reply: Any) -> Mock:
    says = reply if isinstance(reply, Exception) else lambda *_, **__: io.BytesIO(reply.encode())
    monkeypatch.setattr(messenger, "urlopen", urlopen := Mock(side_effect=says))
    return urlopen


def test_the_real_door_is_telegram_with_a_time_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    urlopen = _network(monkeypatch, YES % 31)
    assert messenger.telegram(ENV)("Morning & all") == 31
    (request,), limit = urlopen.call_args
    assert (request.full_url, request.data) == (URL, b"chat_id=42&text=Morning+%26+all")
    for env, named in (
        ({}, "no TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID in the desk's environment"),
        (ENV | {"TELEGRAM_CHAT_ID": " "}, "no TELEGRAM_CHAT_ID in"),
        (ENV | {"TELEGRAM_BOT_TOKEN": "123456:a bad paste"}, "TELEGRAM_BOT_TOKEN is not a bot key"),
        (ENV | {"TELEGRAM_BOT_TOKEN": "\u0661\u0662\u0663:in-no-plain-digits"}, "is not a bot key"),
    ):
        with pytest.raises(ValueError, match=named) as refused:
            messenger.telegram(env)
        assert "bad paste" not in str(refused.value)
    assert limit == {"timeout": 30} and urlopen.call_count == 1


@pytest.mark.parametrize(
    ("reply", "said"),
    [
        ('{"ok": false, "description": "gone"}', "gone"),
        ('{"ok": 1, "result": {"message_id": 3}}', NO),  # yes is true, and nothing like it
        (YES % '"3"', NO),  # never a number made up
        ('{"description": "' + "y" * 300 + '"}', "y" * 200),  # Telegram's reason, and no essay
        (PAD, JUNK % "65537 (char 65536)"),  # no more of an answer is read than that
        (_refused(400, PAD.encode()), "refused, 400: " + JUNK % "65537 (char 65536)"),
        (_refused(400, b'{"ok": false, "description": "chat gone"}'), "refused, 400: chat gone"),
        (_refused(500, (YES % 3).encode()), f"refused, 500: {NO}"),  # a refusal is never a yes
        (_refused(404, b"no page " + ECHO), "refused, 404: " + JUNK % "1 (char 0)"),
        (_refused(404, b'{"description": "' + ECHO + b'"}'), "refused, 404: /bot123456%3AWHO/x"),
        (HTTPError(URL, 502, "", Message(), STALLED), f"refused, 502: {LOST % 'it stalled'}"),
        (URLError(f"lost {URL}"), LOST % "<urlopen error lost https://WHERE:WHO/sendMessage>"),
        (IncompleteRead(b"{"), LOST % "IncompleteRead(1 bytes read)"),
    ],
)
def test_what_telegram_does_not_take_is_undelivered_and_the_key_is_never_shown(
    monkeypatch: pytest.MonkeyPatch, reply: Any, said: str
) -> None:
    _network(monkeypatch, reply)
    with pytest.raises(Undelivered) as no:
        messenger.telegram(ENV)("words")
    told = said.replace("WHERE", "api.telegram.org/bot123456").replace("WHO", "(his key)")
    assert str(no.value) == f"api.telegram.org did not deliver: {told}"  # and not a word more
    assert "his_key" not in told and no.value.__context__ is None  # clear of the network's


def test_the_morning_message_says_whether_anything_stops_the_desk_today(tmp_path: Path) -> None:
    post = _posts()
    book.turn(tmp_path, Switch.DRILLED, MON - timedelta(days=31), "the drill")  # a month to the day
    clearance._keep(tmp_path, (Check(MON - timedelta(minutes=55), ()),))
    _keep(tmp_path, (None, "8", ("VUSA",)), ("5", "8", ()), ("0", "-0.5", ()))
    told = (
        f"🌅 Morning Mon 16 Nov 08:00 UK\n✅ Ready for today (paper)\nGateway answered · account "
        f"check clean · kill switch off, drilled\n{OFF}\n📒 Held: nothing\n📅 Last day on "
        f"record Fri 13 Nov\n⚪ Book made £0.00 after £1,002.00 costs\n🔴 Holding the market "
        "lost £0.50\n🎯 £100.00 short of £100 a day; £1,000.00 short of £1,000"
        "\n📈 0.0% a year on the £234,000 pot"
        "\n🔎 Largest cause: costs of £1,002.00\n"
        "🏁 Verdict: does not count · "
        "0 of 10 clean days in a row, since 2026-11-13 did not count."
    )
    sent = messenger.morning(tmp_path, MON, READY, post, CAP)
    assert sent == Delivery(MON, "morning 2026-11-16", 1, told)
    assert messenger.morning(tmp_path, HALF, GONE, post, CAP) == sent  # one a day, as first told
    # each thing that would refuse every order today, in the refuser's own words
    stopped, named = tmp_path / "stopped", "AAPL: the broker holds 10, the desk's book 0"
    book.turn(stopped, Switch.DRILLED, MON - timedelta(days=32), "the drill")
    book.turn(stopped, Switch.ON, MON - timedelta(hours=9), "his word")
    clearance._keep(stopped, (Check(MON - timedelta(hours=1), (named,)),))
    _keep(stopped, ("5", "8", ()), (None, "8", ("AAPL", "VUSA")))
    told = (
        f"🌅 Morning Mon 16 Nov 08:30 UK\n{STOPPED}\n• the kill switch is on, pulled at "
        f"2026-11-15 23:00 UTC: his word\n• the kill switch was not drilled in the last 31 days"
        f"\n• today's orders: not sent, the check at 07:00 UTC today named: {named}"
        f"\n• {GONE.words.rstrip('.')}\n🔌 Kill: on, pulled at 2026-11-15 23:00 UTC: his word "
        f"· halts: none\n📒 Held: nothing\n📅 Last day on record Thu 12 Nov\n⏸️ No profit "
        "published: book differs from broker on AAPL, VUSA\n🏁 Verdict: does not count · "
        "0 of 10 clean days in a row, since 2026-11-12 did not count."
    )
    assert messenger.morning(stopped, HALF, GONE, post, CAP) == Delivery(HALF, sent.name, 2, told)
    # before the day's check there is no verdict: the card says when it runs, never "NOT ready"
    early = tmp_path / "early"
    book.turn(early, Switch.DRILLED, MON - timedelta(days=3), "the drill")
    waiting = messenger.morning(early, MON - timedelta(hours=2), READY, post, CAP)
    assert (
        waiting and "⏳ Not checked yet: the day's account check runs from 08:00 UK" in waiting.text
    )
    assert "NOT ready" not in waiting.text


def test_the_morning_message_tells_the_heat_of_the_last_day_in_pounds_and_share(
    tmp_path: Path,
) -> None:
    costs, none = Charges(*map(Decimal, ("1", "0", "0", "0", "0"))), Decimal(0)
    kept = day.Record(date(2026, 11, 13), none, costs, none, (), none, 0, heat=Decimal(230))
    book._write(tmp_path / day.RECORDS, [day.HEADER, day._row(kept)])
    sent = messenger.morning(tmp_path, MON, READY, _posts(), CAP)
    assert sent and "heat £230 (2.3%)" in sent.text


def test_the_morning_message_on_the_fullest_day_is_at_most_forty_lines(tmp_path: Path) -> None:
    """OPS-14, read in two minutes: every line held, each one's stop lost and to be put back,
    everything that can stop the day stopping it, three halts, and a last day told in full; at
    the hour the message goes, and late."""
    names, before = [line.symbol for line in LINES], date(2026, 11, 13)
    differ = tuple(f"{s}: the broker holds 10, the desk's book 0" for s in names)
    why = "{0}: 10 held, 0 under a stop; put back B-{0}-stop, selling 10 at 79"
    lost = [halt.Blocked(f"B-{s}-stop", halt.Blocker.BOOK, 0, why.format(s)) for s in names]
    costs, none = Charges(*map(Decimal, ("1", "0", "0", "0", "0"))), Decimal(0)
    kept = day.Record(before, none, costs, none, (), none, 0, heat=Decimal(230))
    for now in (_at("2026-11-16 05:40"), HALF):
        root = tmp_path / f"{now:%H%M}"
        book._record(root, [Fill(f"X{s}", "o", s, 10, Decimal(80), before) for s in names])
        book.turn(root, Switch.DRILLED, MON - timedelta(days=32), "the drill")
        book.turn(root, Switch.ON, MON - timedelta(hours=9), "his word")
        clearance._keep(root, (Check(now - timedelta(minutes=9), differ),))
        for by in ("the crash watch", "the audit", "the book"):
            halt.call(root, MON - timedelta(days=2), "a price looked wrong", by)
        halt.note(root, MON.date(), lost)
        book._write(root / day.RECORDS, [day.HEADER, day._row(kept)])
        sent = messenger.morning(root, now, GONE, _posts(), CAP)
        assert sent and "NOT ready" in sent.text and "heat £230" in sent.text
        assert all(f"{s} 10" in sent.text and f"B-{s}-stop" in sent.text for s in names)
        assert sent.text.count("HALT IN FORCE") == 3
        many = len(sent.text.splitlines())
        assert many <= 40, f"the morning message is {many} lines: he reads it in two minutes"


@pytest.mark.parametrize("day_", ["2026-11-16", "2026-07-01"])  # winter, and summer an hour on
@pytest.mark.parametrize("clock", ["05:49", "08:29"])
@pytest.mark.parametrize("drilled", [True, False])
def test_an_account_not_checked_yet_is_said_at_whatever_hour_the_morning_message_goes(
    tmp_path: Path, day_: str, clock: str, drilled: bool
) -> None:
    now = _at(f"{day_} {clock}")
    now -= venues.uk_time(now).replace(tzinfo=UTC) - now  #: the clock is his, on a UK wall
    if drilled:
        book.turn(tmp_path, Switch.DRILLED, now - timedelta(days=3), "the drill")
    sent = messenger.morning(tmp_path, now, READY, _posts(), CAP)
    assert sent and f"{clock} UK" in sent.text
    want = f"• today's orders: not sent, the paper account has not been checked today, {day_}"
    assert sent.text.count(want) == 1 and "Ready for today" not in sent.text
    #: before the check's own hour, alone, it is still to come; else it is a stop like any other
    assert ("Not checked yet" in sent.text) == (drilled and clock == "05:49")
    assert (STOPPED in sent.text) != ("Not checked yet" in sent.text)


@pytest.mark.parametrize(
    ("moment", "owed", "trades"),
    [
        ("2026-11-16 05:39:59", False, True),  # the start-of-day card goes at 05:40, not before
        ("2026-11-16 05:40", True, True),
        ("2026-11-16 21:59:59", True, True),  # late is better than never, while he is awake
        ("2026-11-16 22:00", False, True),  # then he sleeps, and it is not sent
        ("2026-07-01 04:39:59", False, True),  # summer: 05:40 on a UK clock is 04:40 UTC
        ("2026-07-01 04:40", True, True),
        ("2026-11-14 12:00", False, False),  # a Saturday
        ("2026-12-25 12:00", False, False),  # Christmas Day, a Friday: no venue trades
        ("2026-11-26 12:00", True, True),  # Thanksgiving: London trades, so the desk does
        ("2026-08-31 12:00", True, True),  # the UK's summer bank holiday: New York trades
    ],
)
def test_a_daily_message_is_owed_on_each_day_a_venue_trades_and_never_in_his_night(
    tmp_path: Path, moment: str, owed: bool, trades: bool
) -> None:
    now = _at(moment)
    sent, uk = messenger.morning(tmp_path, now, READY, _posts(), CAP), venues.uk_time(now)
    assert (sent and (sent.name, sent.at)) == ((f"morning {uk.date()}", now) if owed else None)
    early = now.replace(hour=21, minute=4, second=59) + (now - uk.replace(tzinfo=UTC))
    assert messenger.evening(tmp_path, early, READY, _posts()) is None
    told = messenger.evening(tmp_path, early + timedelta(seconds=1), READY, _posts())
    assert (told and told.name) == (f"evening {uk.date()}" if trades else None)


def test_the_evening_message_never_goes_within_five_minutes_of_a_close(tmp_path: Path) -> None:
    for venue in ("LSE", "US"):  # by the one calendar, every session of two years
        for session in venues.sessions(venue, date(2026, 1, 1), date(2027, 12, 31)):
            last = venues.hours(venue, session).auction + timedelta(minutes=4, seconds=59)
            assert messenger.evening(tmp_path, last, READY, _posts()) is None, (venue, session)


def test_the_evening_message_tells_the_fills_the_holdings_and_last_record(tmp_path: Path) -> None:
    said = f"🌙 Evening Mon 16 Nov 21:05 UK\n🧾 Fills today: none\n{ROUND_GAP}{OFF}\n{NOTHING}"
    quiet = Delivery(NINE, "evening 2026-11-16", 1, said)
    assert messenger.evening(tmp_path / "new" / "desk", NINE, READY, _posts()) == quiet
    traded, fills = tmp_path / "traded", (("VUSA", 10, 13), ("AAPL", 9, 13), ("VUSA", 2, 16))
    ledger = [Fill(f"{n}{d}", "o", s, n, Decimal(80), date(2026, 11, d)) for s, n, d in fills]
    book._record(traded, [*ledger, Fill("X4", "o", "AAPL", -4, Decimal(81), MON.date())])
    _keep(traded, (None, "8", ("VUSA",)), ("-1234.5", "8", ()))
    said = (
        f"🌙 Evening Mon 16 Nov 21:05 UK\n⚠️ Paper Gateway not ready just now: ledger as last "
        f"read ({GONE.words[:-1]})\n🧾 Fills today\n🟢 bought 2 VUSA\n🔴 sold 4 AAPL\n"
        f"💷 Costs, last 7 days: £2,004.00\n🔴 Net profit lost £1,234.50 in them\n"
        f"{ROUND_GAP}{OFF}\n"
        "📒 Held: AAPL 5, VUSA 12\n📅 Today Mon 16 Nov is not yet recorded\n"
        "📅 Last day on record Thu 12 Nov (withheld days "
        f"before it)\n🔴 Book lost £1,234.50 after £1,002.00 costs\n🟢 Holding the market "
        "made £8.00\n🎯 £1,334.50 short of £100 a day; £2,234.50 short of £1,000"
        "\n📈 -132.9% a year on the £234,000 pot"
        "\n🔎 Largest cause: the trades lost £232.50 before costs\n"
        "🏁 Verdict: does not count · "
        "0 of 10 clean days in a row, since 2026-11-12 did not count.\n"
        "❌ Why Thu 12 Nov did not count: no order was sent"
    )
    assert messenger.evening(traded, NINE, GONE, _posts()) == Delivery(NINE, quiet.name, 1, said)
    clean = tmp_path / "clean"  # a clean last day: the streak is above 0
    zero, costs = Decimal(0), Charges(*[Decimal(0)] * 5)
    kept = [day.Record(date(2026, 11, 12), Decimal(5), costs, zero, (), zero, 0, (), 0)]
    book._write(clean / day.RECORDS, [day.HEADER, *map(day._row, kept)])
    told = messenger.evening(clean, NINE, READY, _posts())
    assert told and "Verdict: counts · 1 of 10 clean days in a row." in told.text
    assert "Costs, last 7 days: £0.00" in told.text
    assert "🟢 Net profit made £5.00" in told.text
    assert "Blocked signals" not in told.text  # none today: no word
    kept.append(day.Record(MON.date(), Decimal(2), costs, zero, (), zero, 0, (), 3))
    book._write(clean.parent / "blocked" / day.RECORDS, [day.HEADER, *map(day._row, kept)])
    told = messenger.evening(clean.parent / "blocked", NINE, READY, _posts())
    assert told and "🚧 Blocked signals today: 3" in told.text
    assert "Net profit made £7.00" in told.text


def test_the_evening_message_before_todays_record_says_today_is_not_yet_recorded(
    tmp_path: Path,
) -> None:
    zero, costs = Decimal(0), Charges(*[Decimal(0)] * 5)
    row = day.Record(date(2026, 11, 13), zero, costs, zero, (), zero, 0, (), 0)
    book._write(tmp_path / day.RECORDS, [day.HEADER, day._row(row)])
    told = messenger.evening(tmp_path, NINE, READY, _posts())
    want = "📅 Today Mon 16 Nov is not yet recorded\n📅 Last day on record Fri 13 Nov"
    assert told and want in told.text
    row = day.Record(MON.date(), zero, costs, zero, (), zero, 0, (), 0)
    book._write(tmp_path / "on" / day.RECORDS, [day.HEADER, day._row(row)])
    told = messenger.evening(tmp_path / "on", NINE, READY, _posts())
    assert told and "not yet recorded" not in told.text
    morning = messenger.morning(tmp_path, MON, READY, _posts(), CAP)
    assert morning and "not yet recorded" not in morning.text


def test_each_daily_message_names_the_halts_in_force_beside_the_kill_switch(tmp_path: Path) -> None:
    halt.call(tmp_path, MON - timedelta(hours=2), "his word")
    morning = messenger.morning(tmp_path, MON, READY, _posts(), CAP)
    assert morning and "🔌 Kill: off · halts: in force since 2026-11-16 06:00 UTC" in morning.text
    evening = messenger.evening(tmp_path, NINE, READY, _posts())
    assert evening and "🔌 Kill: off · halts: in force since 2026-11-16 06:00 UTC" in evening.text


def test_the_morning_message_tells_each_halt_in_force_with_its_reason_and_days_run(
    tmp_path: Path,
) -> None:
    (quiet := tmp_path / "quiet").mkdir()
    plain = messenger.morning(quiet, MON, READY, _posts(), CAP)
    assert plain and "HALT" not in plain.text
    halt.call(tmp_path, MON - timedelta(days=2), "the broker's prices looked wrong")
    told = messenger.morning(tmp_path, MON, READY, _posts(), CAP)
    assert told and "HALT IN FORCE, day 3" in told.text
    assert "the broker's prices looked wrong" in told.text


def test_a_daily_message_not_delivered_by_its_hour_is_told_once(tmp_path: Path) -> None:
    post, late, nearly = _posts(), NINE.replace(minute=47), NINE.replace(minute=14, second=59)
    owed = MON.replace(hour=5, minute=50)
    with pytest.raises(Undelivered):  # asked, and the door did not take it: that is silence too
        messenger.morning(tmp_path, owed, READY, Mock(side_effect=Undelivered("no network")), CAP)
    assert messenger.watch(tmp_path, owed - timedelta(seconds=1), post) == ()
    assert messenger.watch(tmp_path, _at("2026-11-14 12:00"), post) == ()  # a Saturday owes none
    (alarm,) = messenger.watch(tmp_path, owed, post)
    words = SILENT.format("Morning", "Mon 16 Nov", "05:50", "05:50")
    assert alarm == Delivery(owed, "silence morning 2026-11-16", 1, words)
    assert messenger.watch(tmp_path, nearly, post) == (alarm,)  # no storm
    words = SILENT.format("Evening", "Mon 16 Nov", "21:15", "21:47")
    missed = Delivery(late, "silence evening 2026-11-16", 2, words)
    assert messenger.watch(tmp_path, late, post) == (alarm, missed)
    # the desk back: its late morning message is delivered, and the morning is silent no more
    assert messenger.morning(tmp_path, late, READY, post, CAP) and post.call_count == 3
    assert messenger.watch(tmp_path, late, post) == (missed,)
    # a desk whose messages came by their hours is never called silent, summer or winter
    summer, sunny = tmp_path / "summer", _at("2026-07-01 04:49:59")
    book._record(summer, [Fill("X1", "o", "VUSA", 2, Decimal(80), date(2026, 6, 30))])
    told = (
        f"🌅 Morning Wed 01 Jul 05:49 UK\n{STOPPED}\n• the kill switch was not drilled in the "
        f"last 31 days\n• today's orders: not sent, the paper account has not been checked "
        f"today, 2026-07-01\n{OFF}\n📒 Held: VUSA 2\n📅 No day on the desk's record yet"
    )
    woke = messenger.morning(summer, sunny, READY, post, CAP)
    assert woke and (woke.name, woke.number, woke.text) == ("morning 2026-07-01", 5, told)
    assert messenger.watch(summer, sunny + timedelta(hours=15, minutes=25), post) == ()
    (missed,) = messenger.watch(summer, sunny + timedelta(hours=15, minutes=25, seconds=1), post)
    assert missed.text == SILENT.format("Evening", "Wed 01 Jul", "21:15", "21:15")
    assert messenger.watch(summer, sunny + timedelta(hours=17), post) == (missed,)  # at any hour
    assert messenger.evening(summer, sunny + timedelta(hours=15, minutes=55), READY, post)
    assert messenger.watch(summer, sunny + timedelta(hours=17), post) == () and post.call_count == 8


@pytest.mark.parametrize("daily", [messenger.MORNING, messenger.EVENING])
def test_a_daily_message_suppressed_raises_its_alarm_within_fifteen_minutes(
    tmp_path: Path, daily: Daily
) -> None:
    """MSG-08, the drill: the card never goes, and a look every five minutes from its hour, at
    any phase, has the alarm at his phone inside fifteen minutes; before it is owed, none."""
    due = datetime.combine(MON.date(), daily.start, UTC)  #: a UK clock is UTC on that Monday
    for phase in range(5):
        root, post, first = tmp_path / str(phase), _posts(), due + timedelta(minutes=phase)
        others = {d.name for d in (messenger.MORNING, messenger.EVENING)} - {daily.name}
        for name in others:  #: the day's other card came: the alarm can only be this one's
            messenger.send(root, MON, f"{name} {MON.date()}", "came", post)
        owed = datetime.combine(MON.date(), daily.owed, UTC)
        assert messenger.watch(root, owed - timedelta(seconds=1), post) == ()
        looks = [first + timedelta(minutes=5 * n) for n in range(3)]
        told = [alarm for at in looks for alarm in messenger.watch(root, at, post)]
        assert told, f"{daily.name}: silent past {looks[-1]:%H:%M}, due {due:%H:%M}"
        assert told[0].name == f"silence {daily.name} {MON.date()}"
        assert "DESK SILENT" in told[0].text


def test_a_daily_message_that_comes_after_its_alarm_is_told_as_late_once(tmp_path: Path) -> None:
    post, look, sent = _posts(), _at("2026-11-16 05:51"), _at("2026-11-16 05:58")
    (alarm,) = messenger.watch(tmp_path, look, post)
    assert messenger.morning(tmp_path, sent, READY, post, CAP)
    for minute in (1, 6):  #: silent no more, and told so once
        assert messenger.watch(tmp_path, sent.replace(hour=6, minute=minute), post) == ()
    late = messenger.deliveries(tmp_path)[-1]
    assert (alarm.number, late.name, post.call_count) == (1, "late morning 2026-11-16", 3)
    assert late.text == "🕒 Morning message came late, not missing: sent 05:58 UK, owed by 05:50"
    calm = tmp_path / "calm"  #: one that came by its hour is told nothing more
    assert messenger.morning(calm, look.replace(minute=49), READY, post, CAP)
    assert messenger.watch(calm, look, post) == () and post.call_count == 4


def test_the_desk_not_trading_is_told_once_from_half_past_nine_on_a_day_with_no_fill(
    tmp_path: Path,
) -> None:
    post, half = _posts(), MON.replace(hour=9, minute=30)
    assert messenger.idle(tmp_path, half - timedelta(seconds=1), post) is None
    assert messenger.idle(tmp_path, _at("2026-11-14 10:00"), post) is None  # a Saturday
    told = messenger.idle(tmp_path, half, post)
    assert told and told.name == "idle morning 2026-11-16" and "not trading" in told.text
    assert messenger.idle(tmp_path, half, post) == told and post.call_count == 1
    book._record(tmp_path, [Fill("X1", "o", "VUSA", 2, Decimal(80), date(2026, 11, 16))])
    assert messenger.idle(tmp_path, half.replace(hour=11), post) is None


def test_his_weekly_login_reminder_is_delivered_once_each_sunday(tmp_path: Path) -> None:
    post, sunday = _posts(), _at("2026-11-15 08:00")
    assert messenger.remind(tmp_path, sunday - timedelta(seconds=1), post) is None
    sent = messenger.remind(tmp_path, sunday, post)
    assert sent == Delivery(sunday, "login 2026-11-15", 1, gateway.WEEKLY)
    assert messenger.remind(tmp_path, sunday + timedelta(hours=9), post) == sent
    again = messenger.remind(tmp_path, sunday + timedelta(days=7), post)
    assert again and again.name == "login 2026-11-22" and post.call_count == 2


def test_the_hourly_pnl_goes_once_an_hour_while_a_market_trades(tmp_path: Path) -> None:
    post, words = _posts(), Mock(return_value="the day so far")
    asked = [
        messenger.hourly(tmp_path, _at(f"2026-11-16T{clock}"), words, post)
        for clock in ("07:55", "08:00", "08:40", "09:00", "21:00", "21:05", "22:00")
    ]
    assert [d and d.name for d in asked] == [
        None, "pnl 2026-11-16 08", None, "pnl 2026-11-16 09", "pnl 2026-11-16 21", None, None,
    ]  # fmt: skip
    assert words.call_count == 3 and post.call_count == 3  # the hour's second asking is not made
    sunday = messenger.hourly(tmp_path, _at("2026-11-15T14:00"), words, post)
    assert sunday is None and post.call_count == 3


def test_the_messenger_tells_his_uk_hours_with_no_clock_of_the_gateways(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delattr(gateway, "_uk")
    morning = messenger.morning(tmp_path, _at("2026-07-01T04:40"), READY, _posts(), CAP)
    pnl = messenger.hourly(tmp_path, _at("2026-07-01T07:00"), Mock(return_value="so far"), _posts())
    assert (morning and morning.name, pnl and pnl.name) == (
        "morning 2026-07-01",
        "pnl 2026-07-01 08",
    )


def test_the_evening_message_names_each_lost_stop_once_and_none_on_a_day_without(
    tmp_path: Path,
) -> None:
    lost = halt.Blocked(
        "B1-stop",
        halt.Blocker.BOOK,
        0,
        "VUSA: 5 held, 0 under a stop; put back B1-stop, selling 5 at 79",
    )
    quiet, loud = tmp_path / "quiet", tmp_path / "loud"
    halt.note(quiet, MON.date(), [])
    halt.note(loud, MON.date(), [lost])
    said = messenger.evening(quiet, NINE, READY, _posts())
    assert said is not None and "Lost stops" not in said.text
    tell = messenger.evening(loud, NINE, READY, _posts())
    assert tell is not None and tell.text.count("B1-stop, selling 5 at 79") == 1
    assert "🔻 Lost stops to put back: B1-stop, selling 5 at 79" in tell.text
    early = messenger.morning(loud, _at("2026-11-16T08:05"), READY, _posts(), CAP)
    assert early is not None and early.text.count("B1-stop, selling 5 at 79") == 1


def test_the_evening_message_tells_a_stops_fill_with_its_buy_and_result_after_costs(
    tmp_path: Path,
) -> None:
    buy, stop = date(2026, 11, 13), MON.date()
    for on in (buy, stop):
        book.record_rates(tmp_path, on, {"GBP": Decimal(1)})
    ledger = [
        Fill("B1", "o-1", "VUSA", 23, Decimal("104.92"), buy),
        Fill("S1", "o-1-stop", "VUSA", -20, Decimal("94.38"), stop),
        Fill("S2", "s-9", "VUSA", -3, Decimal("95"), stop),
    ]
    book._record(tmp_path, ledger)
    told = messenger.evening(tmp_path, NINE, READY, _posts())
    trip = book.round_trips(tmp_path, LINES)[0]  #: the stop's 20 shares, priced by the cost model
    assert trip.sell.order_id == "o-1-stop" and trip.profit < 0
    assert (
        told
        and (
            f"🛑 VUSA's stop filled: 20 sold @ 94.38 (bought 104.92)\n🔴 Result lost "
            f"£{-trip.profit:,.2f} after costs\n🧾 Fills today\n🔴 sold 20 VUSA\n🔴 sold 3 VUSA"
        )
        in told.text
    )


def test_each_fill_of_today_is_told_once_london_in_one_line_zoo_and_desk_alike(
    tmp_path: Path,
) -> None:
    monday, post = date(2026, 11, 30), _posts()
    book._record(
        tmp_path,
        [
            Fill("E0", "20261127-ma_cross-VUSA", "VUSA", 2, Decimal(80), date(2026, 11, 27)),
            Fill("E1", "20261130-zoo_gap_and_go_5m-3LGO", "3LGO", 1, Decimal("41.25"), monday),
            Fill("E2", "20261130-ma_cross-VUSA-r1", "VUSA", -2, Decimal("80.5"), monday),
            Fill("E3", "20261130-ma_cross-ISF-stop", "ISF", -3, Decimal("8.12"), monday),
        ],
    )
    first = _at("2026-11-30 08:05")
    told = messenger.fills(tmp_path, first, post)
    assert [(d.name, d.text) for d in told] == [
        (
            "fill E1 E2 E3",
            "08:05 UK · 3LGO · zoo_gap_and_go_5m · BUY · 1 share · 41.25; "
            "VUSA · ma_cross · SELL · 2 shares · 80.5; ISF · ma_cross · SELL · 3 shares · 8.12",
        )
    ]
    assert messenger.fills(tmp_path, first + timedelta(minutes=5), post) == told
    assert post.call_count == 1  #: never twice, and the 27th's fill never told on the 30th


def test_a_fill_the_broker_corrects_is_never_told_again(tmp_path: Path) -> None:
    monday, post, at = date(2026, 11, 30), _posts(), _at("2026-11-30 09:05")
    book._record(tmp_path, [Fill("0001.01", "20261130-ma_cross-ISF", "ISF", 3, Decimal(8), monday)])
    (first,) = messenger.fills(tmp_path, at, post)
    book._record(tmp_path, [Fill("0001.02", "20261130-ma_cross-ISF", "ISF", 3, Decimal(9), monday)])
    assert messenger.fills(tmp_path, at.replace(hour=10), post) == (first,)
    assert first.name == "fill 0001" and post.call_count == 1


def test_the_evening_on_his_phone_never_says_no_day_when_an_older_one_is_kept(
    tmp_path: Path,
) -> None:
    """28 Dec 21:07: records to the 24th, told as none at all."""
    _keep(tmp_path, ("8", "1", ()))
    head = "evening Mon 16 Nov 21:05 UK"
    told = messenger._brief(tmp_path, MON.date(), head, READY, "")
    assert "Today not on record yet; last Wed 11 Nov" in told and "No day on" not in told
