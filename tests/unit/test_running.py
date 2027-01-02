"""The desk unattended: each step does what is owed once, recovery first, and he is told."""

from __future__ import annotations

import csv
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest
import test_placing as tp
from test_paper import FLAT, Said, _account, _but, _gateway, _order
from test_reports import AAPL, BOUGHT, DONE, END, IITU, LISTED, SMGB

from desk import (
    book,
    clearance,
    conformance,
    day,
    gateway,
    goflat,
    halt,
    intraday,
    keeper,
    kill,
    listing,
    messenger,
    orders,
    paper,
    placing,
    running,
    running_notes,
    running_parts,
    trend,
    venues,
    watch,
)
from desk.bars import Five, writing
from desk.book import Switch
from desk.book_parts import keep
from desk.broker import Fill, Pretend
from desk.clearance import Check
from desk.lines import LINES, TRADED, YARDSTICK, Line
from desk.orders import Order, Settings
from desk.placing_parts import Ended
from desk.running_notes import Desk, Note
from desk.store import Bar

MON, ID, OLD = (
    tp.AT + timedelta(hours=1),
    "20261113-bollinger_pullback-IITU",
    "20261112-rsi2_pullback-IITU",
)
OPEN, SHUT = MON.replace(hour=14, minute=35), MON.replace(hour=21, minute=39)
DAY = timedelta(days=1)
SPAN = date(2026, 7, 1), date(2026, 11, 30)
VOLUME = 10**7  #: shares a day, so the 1% liquidity cap never shrinks an order
DAYS = [date(2026, 10, 16) + timedelta(days=n) for n in range(29)]
ACCOUNT, FILLS, ASKED = tp.ACCOUNT, tp.FILLS, tp.ASKED
#: Twenty-one sessions to Friday the 13th: a pound up and down, the last close one Bollinger buys.
FLAT_, DIP = (
    tuple(
        Bar(on, c, c + 1, c - 1, c, VOLUME)
        for on, c in zip([d for d in DAYS if d.weekday() < 5], map(Decimal, closes), strict=True)
    )
    for closes in ([40 + n % 2 for n in range(21)], [*[40 + n % 2 for n in range(20)], 36])
)
#: The buy of 26 at 36 and its stop a tenth under, in pence, as the gateway is sent them; the
#: stop as the broker then lists it, the buy ended, and its fill of that morning.
BOTH = tp._msg({16: "BUY", 26: ID, 27: "0"}) + tp._msg(
    tp.AT_STOP | {1: "42", 20: "3240.00", 26: f"{ID}-stop", 28: "41"}
)
CHILD = _order("42", "SELL STP 3240.0", f"{ID}-stop", "PreSubmitted")
MOVED = _order("43", "SELL STP 3379.0", f"{ID}-stop", "PreSubmitted")
AFTER = _account([tp.HELD, FLAT], *MOVED)  # the stop where the book kept it once moved
UNDER, ENDED = _account([tp.HELD, FLAT], *CHILD), [_but(DONE, 22, ID), ("102",)]
MADE = _but(_but(BOUGHT, 26, ID), 15, "20261116 09:05:06 MET")
FILL = Fill(BOUGHT[14], ID, "IITU", 26, Decimal("37.55"), MON.date())
SOLD = _but(_but(_but(MADE, 18, "SLD"), 14, "0000e859.6553f2a9.01.01"), 26, "a-sale")
BEFORE = Fill("0000e859.6553f2a0.01.01", OLD, "IITU", 26, Decimal(36), date(2026, 11, 13))
STOP_7 = _order("7", "SELL STP", f"{OLD}-stop", "PreSubmitted")  # the line's stop, at 171.5
NAMED = "IITU: the desk's own stop resting at the broker is for 26, the desk's book 0"
RATES = {"GBP": Decimal(1), "USD": Decimal("0.8")}
#: The same bars with Monday's and Tuesday's, each a pound up; and a round's last words.
UP = Decimal(41)
WEEK = (*FLAT_, *(Bar(SHUT.date() + timedelta(days=n), UP, UP, UP, UP, VOLUME) for n in (0, 1)))
JULY = tuple(
    Bar(d, *(Decimal(40),) * 4, VOLUME)
    for d in venues.sessions("LSE", date(2026, 6, 1), date(2026, 7, 3))
)
OUT = "Left out, parked or with no bar of {} Nov: {}."


def fast_store(hot: Path, price: int = 40) -> None:
    sessions = (venues.hours("LSE", on) for on in venues.sessions("LSE", *SPAN))
    every = [hours.open + n * timedelta(minutes=5) for hours in sessions for n in range(102)]
    with writing(hot) as round_:
        round_.five(YARDSTICK, [Five(at, *(Decimal(price),) * 4, 1) for at in every])


def _desk(root: Path, fetch: Mock | None = None, **bars: Sequence[Bar]) -> tuple[Desk, Mock]:
    """A desk of £4,750, never drilled, its bars saved: SMGB's the store has parked."""
    lines, post = {"IITU": IITU, "AAPL": AAPL, "SMGB": SMGB, "VUAG": YARDSTICK}, Mock()
    lines |= {line.symbol: line for line in LINES if line.symbol in trend.INDEX.values()}
    post.side_effect = range(1, 99)
    flat = {"VUAG": FLAT_} | dict.fromkeys(trend.INDEX.values(), WEEK)
    given = {lines[name]: series for name, series in (flat | bars).items()}
    index = {lines[name] for name in trend.INDEX.values()}

    def before(today: date) -> tuple[dict[Line, Sequence[Bar]], set[str]]:
        return {
            ln: [b for b in series if b.day < today] if ln in index else series
            for ln, series in given.items()
        }, {"SMGB"}

    saved, hot = Mock(side_effect=before), root.parent / f"{root.name}.db"
    fast_store(hot)
    root.mkdir(parents=True, exist_ok=True)  # a Bank Rate of nil: idle cash earns, and tells, none
    (root / "bank-rate.txt").write_text("2020-01-01 0.00\n", encoding="utf-8")
    return Desk(
        root,
        Settings(Decimal(4750)),
        post,
        fetch or Mock(return_value=RATES),
        hot,
        saved,
        paper.Door(paper.DESK),
    ), post


def test_the_tests_desk_holds_each_venues_index_line(tmp_path: Path) -> None:
    held = {line.symbol for line in _desk(tmp_path)[0].held(MON.date())[0]}
    assert set(trend.INDEX.values()) <= held
    own = _desk(tmp_path, SPY=DIP)[0].held(MON.date())[0]
    assert own[next(line for line in own if line.symbol == "SPY")] == list(DIP)


def _step(patch: pytest.MonkeyPatch, desk: Desk, now: datetime, *answers: Said) -> list[bytes]:
    patch.setattr(listing, "read", lambda _, _door: LISTED)
    sent = _gateway(patch, [], *answers)
    running.step(desk, now)
    return sent[1:]  # after the knock


def _kept(root: Path) -> str:
    """The morning message whole, as the delivery record keeps it."""
    return next(d.text for d in messenger.deliveries(root) if d.name.startswith("morning"))


def _told(door: object) -> list[Any]:
    assert isinstance(door, Mock)
    return [call.args[0] for call in door.call_args_list]


def test_at_each_open_the_step_checks_the_account_and_sends_the_days_orders_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, post = _desk(tmp_path, IITU=DIP, AAPL=DIP, SMGB=DIP)
    assert _step(monkeypatch, desk, MON.replace(hour=5, minute=35)) == []  # he sleeps: a knock
    assert not (clearance.checks(tmp_path) or post.called or book.switch(tmp_path))
    # London is open: ledger, kill switch's drill (no order goes before it), the day's check, then
    # London's lines: the broker asked of the order, the book set against the account, the buy sent
    # with its stop. New York's line waits for its own open, and a parked line is left out, named
    asks: list[Said] = [tp.EMPTY, [("102",)], [END]]
    none: Said = [END]
    place: list[Said] = [[], tp.EMPTY, tp.FILLING, UNDER, ENDED, [MADE, END], UNDER, [MADE, END]]
    stop: list[Said] = [UNDER, UNDER, tp.RESTS, [tp.ENDED_42], UNDER]  # and the stop moved
    sent = _step(
        monkeypatch, desk, MON, none, tp.EMPTY, none, *asks, none, *asks[:1] * 2, *place, *stop
    )
    assert sent[:10] == [FILLS, ACCOUNT, FILLS, *ASKED, FILLS, ACCOUNT, ACCOUNT, b""]
    assert sent[10:-4] == [ACCOUNT, BOTH, *ASKED, ACCOUNT, FILLS]
    # filled at 37.55, its stop is moved to a tenth under (3379p): the new one before the old goes
    assert sent[-4:-2] == [ACCOUNT] * 2 and b"3379.00" in sent[-2] and sent[-1] == tp.CANCEL_42
    assert book.fills(tmp_path) == (FILL,) and clearance.checks(tmp_path) == (Check(MON, ()),)
    words = f"London, today's orders: {ID}, 26 shares done. {OUT.format('Fri 13', 'SMGB')}"
    assert running_notes.notes(tmp_path) == (Note(MON, "orders LSE", words),)
    morning, filled, orders = _told(post)  # he is told, each thing once, each fill in a line
    assert filled.startswith(
        "09:05 UK · IITU · bollinger_pullback · BUY · 26 shares · 37.55 · Bollinger"
    )
    assert filled.endswith("then the desk's own stop")
    assert morning.startswith("✅ Desk ready · Mon 16 Nov 09:05\n")  # two short lines on his phone
    kept = _kept(tmp_path)  # and the whole of it on the record
    assert "✅ Ready for today (paper)" in kept and "📒 Held: IITU 26" in kept and orders == words
    # the next step sends nothing: while a market is open the broker's fills are read, no more
    later = MON + timedelta(minutes=5)
    assert _step(monkeypatch, desk, later, [MADE, END]) == [FILLS] and post.call_count == 3
    # New York opens, the kill switch on: the account is checked again, and its round is done
    # with every order refused in the switch's words. Nothing of it is asked for again today
    book.turn(tmp_path, Switch.ON, later, "his word")
    answers: list[Said] = [[MADE, END], AFTER, [MADE, END], AFTER, [("102",)], [MADE, END]]
    assert _step(monkeypatch, desk, OPEN, *answers) == [FILLS, ACCOUNT, FILLS, *ASKED]
    said = running_notes.notes(tmp_path)[-1]
    assert said[:2] == (OPEN, "orders US") and len(clearance.checks(tmp_path)) == 2
    assert "bollinger_pullback-AAPL, 0 shares done" in said.words and "his word" in said.words
    assert _step(monkeypatch, desk, OPEN, [MADE, END]) == [FILLS] and _told(post)[3:] == [said[2]]
    assert _told(desk.held) == [MON.date()] * 7  # five looks of the crash watch, two rounds
    assert [(at, to) for at, to, _ in book.switch(tmp_path)][:-1] == [(MON, Switch.DRILLED)]
    # yesterday's round is not today's, and a line with no bar of the session before is left
    # out and named, never passed over in silence
    quiet, _ = _desk(tmp_path / "quiet", IITU=FLAT_)
    for now in (MON, MON + DAY):
        assert _step(monkeypatch, quiet, now, none, tp.EMPTY, none) == [FILLS, ACCOUNT, FILLS]
    first, second = running_notes.notes(quiet.root)
    assert first[::2] == (MON, "London, today's orders: none sent in this round.")
    assert second[::2] == (MON + DAY, f"{first.words} {OUT.format('Mon 16', 'IITU, VUAG')}")
    # a round is owed only while its venue trades: in London's closing auction none is begun
    # (Thanksgiving: New York is shut all day)
    auction = MON.replace(day=26, hour=16, minute=31)
    assert _step(monkeypatch, quiet, auction, none, tp.EMPTY) == [FILLS, ACCOUNT]
    assert len(running_notes.notes(quiet.root)) == 2
    days = [MON, MON + DAY, auction]  # the drill is each day's own, made once
    assert [turn[:2] for turn in book.switch(quiet.root)] == [(at, Switch.DRILLED) for at in days]
    # the hour he wakes is on a UK clock: 07:00 UTC in summer (a Saturday: the check alone)
    (summer, door), july = (
        _desk(tmp_path / "summer", VUAG=JULY),
        datetime(2026, 7, 4, 6, 59, tzinfo=UTC),
    )
    for seconds, news in enumerate(("news kept for the hour he wakes", "and more, a second on")):
        running_notes._note(summer.root, july + timedelta(seconds=seconds), "recovered", news)
    assert _step(monkeypatch, summer, july) == [] and not door.called
    with pytest.raises(ConnectionError):  # and a check that did not come back is run again
        _step(monkeypatch, summer, july + timedelta(minutes=1), none, [])
    assert _told(door)[:2] == ["news kept for the hour he wakes", "and more, a second on"]
    july += timedelta(minutes=5)
    sent = _step(monkeypatch, summer, july + timedelta(minutes=1), none, tp.EMPTY)
    assert sent == [FILLS, ACCOUNT] and len(book.switch(summer.root)) == 1  # its drill, once


def test_a_put_right_repeated_at_every_step_is_told_once_a_day_and_a_new_one_is_told_at_once(
    tmp_path: Path,
) -> None:
    refused = "VUAG left as it is"
    for step in range(5):  # one refused stop, put right at five steps
        running_notes._note(tmp_path, MON + timedelta(minutes=5 * step), "recovered", refused)
    running_notes._note(tmp_path, MON + timedelta(minutes=30), "recovered", "IITU left as it is")
    running_notes._note(tmp_path, MON + DAY, "recovered", refused)  # the next day, told again
    assert [(n.at, n.words) for n in running_notes.notes(tmp_path)] == [
        (MON, refused),
        (MON + timedelta(minutes=30), "IITU left as it is"),
        (MON + DAY, refused),
    ]


def test_the_steps_ledger_and_recovery_hand_collect_the_lines_settings_and_tell(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, _ = _desk(tmp_path)
    seen = Mock()
    monkeypatch.setattr(book, "collect", seen)
    monkeypatch.setattr(
        clearance, "check", lambda *_: Mock(found=(f"a stranger, {clearance.NOT_OURS}",))
    )
    monkeypatch.setattr(running, "recover", lambda *args: (args[-1](), ("put right",))[1])
    broker = Mock()
    running._collect(desk, broker, MON)  # the step's own ledger read
    assert not running._clean(desk, broker, LISTED, MON)  # the recovery's, then no order goes
    assert seen.call_count == 2
    for call in seen.call_args_list:
        assert call.args[:4] == (tmp_path, broker, TRADED, desk.room)
        call.args[4]("gap", "words")  # the tell reaches his notes
    assert [n.what for n in running_notes.notes(tmp_path)].count("gap") == 2
    assert book.rates_kept(tmp_path)[(MON.date(), "USD")] == RATES["USD"]  # rates kept first


def test_what_a_desk_that_died_part_way_left_at_the_broker_is_put_right(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def recover(root: Path, *answers: Said) -> tuple[tuple[str, ...], list[bytes]]:
        sent = _gateway(monkeypatch, *answers[:1], *answers)  # the account as found is read first
        broker = tp._paper(root)
        return running.recover(
            root,
            broker,
            LISTED,
            MON.date(),
            paper.Door(paper.DESK),
            partial(book.collect, root, broker),
        ), sent[1:]

    idle, part, unheld = (tmp_path / name for name in ("idle", "part", "unheld"))
    for root in (tmp_path, idle, part, unheld):
        kill.drill(root, MON)
    book._record(tmp_path, [BEFORE])
    # it died once its buy had filled: the line is under two stops, the old and the buy's. One
    # for all the shares, at the buy's level, is rested first; only then are the two cancelled
    two, lots = _account([tp.LOTS], *CHILD, *STOP_7), tp._msg(tp.AT_STOP | {17: "52"})
    all_ = tp._msg(tp.AT_STOP | {17: "52", 20: "3240.0", 26: f"{ID}-stop"})
    did, sent = recover(tmp_path, two, [MADE, END], two, tp.RESTS, [tp.ENDED_7, tp.ENDED_42])
    assert did == ("IITU left under one stop for 52 shares",) and lots != all_
    assert sent == [ACCOUNT, FILLS, ACCOUNT, all_, tp.CANCEL_42 + tp.CANCEL_7]
    # it died with its buy still working: the buy is cancelled, and the stop that came with it,
    # of a buy that bought nothing, gives the line no level: the line keeps its own
    book._record(idle, [BEFORE])
    buying = _order("41", "BUY MKT", ID, "Submitted")
    working = _account([tp.HELD], *STOP_7, *buying, *CHILD)
    gone, left = [_but(tp.MINE[1], 2, "Cancelled")], _account([tp.HELD], *STOP_7, *CHILD)
    did, sent = recover(idle, working, gone, [END], left, [tp.ENDED_42])
    assert did == (f"cancelled {ID}, left working", "IITU left under one stop for 26 shares")
    assert sent == [ACCOUNT, tp.CANCEL, FILLS, ACCOUNT, tp.CANCEL_42]
    assert [row[0] for row in csv.reader((idle / book.CANCELS).open())] == [ID]  # R-RUNNER-394
    # that buy had bought ten, and the broker ended its stop with it: the ten are given a stop
    # at the level the buy's own had, known from the account as it was found
    ten = [_but(tp.HELD, 14, "10")]
    found, bare = _account(ten, *buying, *CHILD), _account(ten)
    did, sent = recover(part, found, gone, [_but(MADE, 19, "10"), END], bare, tp.RESTS)
    rested = tp._msg(tp.AT_STOP | {17: "10", 20: "3240.0", 26: f"{ID}-stop"})
    assert sent == [ACCOUNT, tp.CANCEL, FILLS, ACCOUNT, rested] and "for 10 shares" in did[1]
    # and had it bought nothing, on a line not held: with the buy cancelled nothing is left
    did, sent = recover(unheld, _account([FLAT], *buying, *CHILD), gone, [END], _account([FLAT]))
    assert did == (f"cancelled {ID}, left working",) and sent[1:] == [tp.CANCEL, FILLS, ACCOUNT]
    # a stop the broker is not holding protects nothing: one is rested, then that one cancelled
    limbo = _account([tp.HELD], *_order("7", "SELL STP", f"{OLD}-stop", "Inactive"))
    did, sent = recover(idle, limbo, [END], limbo, tp.RESTS, [tp.ENDED_7])
    rested = tp._msg(tp.AT_STOP | {20: "171.5", 26: f"{OLD}-stop"})
    assert sent == [ACCOUNT, FILLS, ACCOUNT, rested, tp.CANCEL_7] and len(did) == 1
    # held with no stop at all, its shares the book's: the newest buy's stop goes back at the
    # level the book kept for it (R-MONEY-30); with no level kept, it is left as it is
    lost, bare = tmp_path / "lost", _account([tp.HELD])
    kill.drill(lost, MON)
    book._record(lost, [BEFORE])
    assert recover(lost, bare, [END], bare) == ((), [ACCOUNT, FILLS, ACCOUNT])
    keep(lost / book.STOPS, [book.LEVELS, (f"{OLD}-stop", Decimal("324"))])
    did, sent = recover(lost, bare, [END], bare, tp.RESTS)
    want = tp._msg(tp.AT_STOP | {17: "26", 20: "32400.00", 26: f"{OLD}-stop"})
    assert want in sent
    assert did == ("IITU left under one stop for 26 shares",)
    # a line settled is left alone; so is one whose shares are not the book's (here the sale
    # the broker made is in no answer), and one whose only stop is of a buy the ledger lacks
    stranger = _account([tp.HELD], *_order("7", "SELL STP", "x-stop", "PreSubmitted", 20))
    for account in (_account([tp.HELD], *STOP_7), _account([FLAT], *STOP_7), stranger):
        did, sent = recover(idle, account, [END], account)
        assert (did, sent) == ((), [ACCOUNT, FILLS, ACCOUNT])
    # nothing is asked while the kill switch is on, or on a desk never drilled
    book.turn(idle, Switch.ON, MON, "his word")
    for root in (idle, tmp_path / "new"):
        assert recover(root) == ((), [])


def test_a_line_only_the_zoo_holds_under_its_own_stop_is_left_as_it_is_after_a_restart(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    zoo = "20261113-zoo_rsi2-IITU"
    zoo_stop = _order("9", "SELL STP", f"{zoo}-stop", "PreSubmitted", 1, "224")
    desk_stop = _order("7", "SELL STP 32400", f"{ID}-stop", "PreSubmitted", 24)
    bought = Fill("e2", zoo, "IITU", 1, Decimal(36), MON.date())
    desk = Fill("e1", ID, "IITU", 24, Decimal(36), MON.date())
    # the zoo's one share under its own stop; and 24 of the desk's beside the zoo's one
    for name, held, fills, stops, rests in (
        ("zoo", 1, [bought], zoo_stop, []),
        ("both", 25, [desk, bought], (*desk_stop, *zoo_stop), []),
        ("lost", 25, [desk, bought], zoo_stop, [tp.RESTS]),
    ):
        root = tmp_path / name
        kill.drill(root, MON)
        book._record(root, fills)
        keep(root / book.STOPS, [book.LEVELS, (f"{fills[0].order_id}-stop", Decimal("324"))])
        account = _account([_but(tp.HELD, 14, str(held))], *stops)
        sent = _gateway(monkeypatch, account, account, [END], account, *rests)
        broker = tp._paper(root)
        did = running.recover(
            root,
            broker,
            LISTED,
            MON.date(),
            paper.Door(paper.DESK),
            partial(book.collect, root, broker),
        )
        if rests:  # the desk's lost stop is given back for its own 24, never the zoo's one too
            want = tp._msg(tp.AT_STOP | {17: "24", 20: "32400.00", 26: f"{ID}-stop"})
            assert did == ("IITU left under one stop for 24 shares",) and want in sent
        else:
            assert did == () and sent[1:] == [ACCOUNT, FILLS, ACCOUNT]


def test_a_held_zoo_line_whose_stop_is_gone_is_given_its_stop_back(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    zoo = "20261113-zoo_rsi2-IITU"
    kill.drill(tmp_path, MON)
    book._record(tmp_path, [Fill("e1", zoo, "IITU", 1, Decimal(36), MON.date())])
    keep(tmp_path / book.STOPS, [book.LEVELS, (f"{zoo}-stop", Decimal("324"))])
    bare = _account([_but(tp.HELD, 14, "1")])
    rests = [_but(tp.RESTS[0], 9, str(paper.ZOO_CLIENT))]  # the zoo's own client is told it rests
    sent = _gateway(monkeypatch, bare, bare, [END], bare, rests)
    broker = tp._paper(tmp_path)

    running.recover(
        tmp_path,
        broker,
        LISTED,
        MON.date(),
        paper.Door(paper.DESK),
        partial(book.collect, tmp_path, broker),
    )

    want = tp._msg(tp.AT_STOP | {17: "1", 20: "32400.00", 26: f"{zoo}-stop"})
    assert want in sent
    # the zoo's share since sold under another id (go flat) and one bought by the desk: none is
    # the zoo's, and no stop of its own is rested for it
    sold = Fill("e2", "20261113-goflat-IITU", "IITU", -1, Decimal(36), MON.date())
    book._record(tmp_path, [sold, Fill("e3", ID, "IITU", 1, Decimal(36), MON.date())])
    sent = _gateway(monkeypatch, bare, bare, bare)
    running.recover(tmp_path, broker, LISTED, MON.date(), paper.Door(paper.DESK), lambda: None)
    assert sent[1:] == [ACCOUNT, ACCOUNT]


def test_a_check_that_names_what_a_dead_desk_left_is_run_again_once_it_is_put_right(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # it died once its sale had filled: the line's stop still rests, for shares no longer held,
    # and could sell short. The check names it, the stop is cancelled, the next check is clean
    bare, sold = _account([FLAT], *STOP_7), [SOLD, END]
    put: list[Said] = [sold, bare, bare, bare, sold, bare, [tp.ENDED_7], tp.EMPTY, sold]
    wire = [FILLS, ACCOUNT, ACCOUNT, ACCOUNT, FILLS, ACCOUNT, tp.CANCEL_7, ACCOUNT, FILLS]
    desk, post = _desk(tmp_path, IITU=FLAT_)
    late, door = _desk(tmp_path / "late", IITU=WEEK, VUAG=WEEK)
    for root in (tmp_path, late.root):  # Friday's buy, and Friday's record of it
        book._record(root, [BEFORE])
        book._write(root / day.RECORDS, [day.HEADER, (BEFORE.day, *[0] * 7, 936, 1)])
    assert _step(monkeypatch, desk, MON, *put) == wire
    assert clearance.checks(tmp_path) == (Check(MON, (NAMED,)), Check(MON, ()))
    what = [note.what for note in running_notes.notes(tmp_path)]
    assert what == ["recovered", "orders LSE"] and book.positions(tmp_path) == {}
    assert _told(post)[1] == "09:05 UK · IITU · SELL · 26 shares · 37.55"
    assert "IITU left under no stop, none of it held" in _told(post)[2]
    assert _told(post)[3] == "London, today's orders: none sent in this round."
    # started again only once the markets are shut, it is put right before the day's record,
    # which then carries a profit: the book is the broker's
    assert _step(monkeypatch, late, SHUT, *put, tp.EMPTY, tp.EMPTY) == [*wire, ACCOUNT, ACCOUNT]
    (_, record), (note,) = day.records(late.root), running_notes.notes(late.root)
    assert record.day == MON.date() and record.profit is not None and not record.mismatches
    assert note.what == "recovered" and _told(door)[-1] == note.words
    # someone else's order is nothing the desk can put right: no order goes, he is told once
    # that day, and the account is checked again at each step while a round is owed
    other, bell = _desk(tmp_path / "other", IITU=DIP)
    theirs = _account([FLAT], *_order("7", "SELL STP", "x", "PreSubmitted", client="31"))
    for now in (MON, MON + timedelta(minutes=5)):
        sent = _step(monkeypatch, other, now, [END], theirs, theirs, theirs, [END], theirs)
        assert sent == [FILLS, ACCOUNT, ACCOUNT, ACCOUNT, FILLS, ACCOUNT]
    (unclean,) = running_notes.notes(other.root)
    assert unclean[:2] == (MON, "unclean") and "not the desk's own" in unclean.words
    assert len(clearance.checks(other.root)) == 2
    morning, told = _told(bell)
    assert "NOT ready" in morning and "would send NO order today" in _kept(other.root)
    assert told == unclean.words


def test_a_day_the_store_has_not_readied_is_not_yet_owed_and_the_step_is_done(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, post = _desk(tmp_path, IITU=WEEK, VUAG=WEEK)
    clearance._keep(tmp_path, (Check(MON, ()),))
    held = desk.held
    assert isinstance(held, Mock)
    ready, store = held(MON.date()), {"readied": False}

    def door(on: date) -> Any:  # the crash watch reads today's; only tomorrow's is not yet readied
        if on > MON.date() and not store["readied"]:
            raise keeper.Stale("AAPL: no US bars before 2026-11-17 are held: late")
        return ready

    held.side_effect = door
    for later in (SHUT, SHUT + timedelta(minutes=5)):  # the step is done, the record still owed
        assert _step(monkeypatch, desk, later) == [] and not day.records(tmp_path)
    (told,) = (n for n in running_notes.notes(tmp_path) if "not readied" in n.what)
    assert "AAPL: no US bars" in told.words  # said once, by name
    store["readied"] = True  # the store readies it: the next step publishes the day
    read: list[Said] = [[END], tp.EMPTY, [END], tp.EMPTY, tp.EMPTY]
    _step(monkeypatch, desk, SHUT + timedelta(minutes=10), *read)
    assert [r.day for r in day.records(tmp_path)] == [MON.date()]


def test_the_days_record_is_made_once_every_market_is_shut_and_a_missed_session_first(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, post = _desk(tmp_path, IITU=WEEK, VUAG=WEEK)
    clearance._keep(tmp_path, (Check(MON, ()),))
    assert (
        _step(monkeypatch, desk, SHUT - timedelta(minutes=1)) == []
    )  # 21:39: New York's closes are kept
    # the account is checked, then the book set against the broker's for the record
    read: list[Said] = [[END], tp.EMPTY, [END], tp.EMPTY, tp.EMPTY]
    assert _step(monkeypatch, desk, SHUT, *read) == [FILLS, ACCOUNT, FILLS, ACCOUNT, ACCOUNT]
    (record,) = day.records(tmp_path)
    assert (record.day, record.profit, record.market) == (MON.date(), Decimal(0), Decimal("118.75"))
    assert "No day on the desk's record yet" in _told(post)[-1]  # the evening, told at 21:05
    assert _step(monkeypatch, desk, SHUT + timedelta(minutes=5)) == []  # made once
    # an account that is not the book does not hold the record back: it is made, the profit
    # withheld (someone's shares on the account: nothing the desk can put right)
    odd, _ = _desk(tmp_path / "odd", VUAG=WEEK)
    theirs: list[Said] = [[END], tp.BARE, tp.BARE, tp.BARE, [END], tp.BARE, [END], tp.BARE, tp.BARE]
    assert len(_step(monkeypatch, odd, SHUT, *theirs)) == 9
    (withheld,) = day.records(odd.root)
    assert withheld.profit is None and withheld.mismatches == ("IITU",)
    # a desk that was off since Friday's buy: each session it missed gets its own record, the
    # oldest first, from the bars saved by that day's end and at that day's own kept rates
    asked = Mock(return_value=RATES)
    missed, tuesday = _desk(tmp_path / "missed", asked, IITU=WEEK, VUAG=WEEK)
    book._record(missed.root, [BEFORE])
    held: list[Said] = [[END], *[_account([tp.HELD], *STOP_7)] * 2]  # the line under its stop
    sent = _step(monkeypatch, missed, SHUT + timedelta(days=1), *held[:2], *held * 3)
    assert sent == [FILLS, ACCOUNT, *[FILLS, ACCOUNT, ACCOUNT] * 3]
    days = [date(2026, 11, n) for n in (13, 16, 17)]
    assert [r.day for r in day.records(missed.root)] == days
    assert "📅 Last day on record Tue 17 Nov" in messenger.deliveries(missed.root)[-1].text  # whole
    assert _told(asked) == [days[-1], *days[:2]]  # today's first, for the collect
    assert _told(missed.held)[
        1:
    ] == [  # after the crash watch's look: the store's word on today's, then each day's
        days[-1] + timedelta(days=1),
        *(on + timedelta(days=1) for on in days),
    ]
    assert [book.rate(missed.root, "GBP", on) for on in days] == [1, 1, 1]


def test_a_step_runs_its_rounds_then_names_each_message_his_phone_did_not_take(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, post = _desk(tmp_path)
    owed = {"watch a": "a crash", "watch b": "a line's fall"}
    monkeypatch.setattr(watch, "look", Mock(return_value=watch.Look(MON, (), {}, owed=owed)))
    post.side_effect = messenger.Undelivered("phone down")
    work = Mock(side_effect=lambda *_: post.assert_not_called())
    monkeypatch.setattr(running, "_work", work)
    ready = gateway.Known(gateway.State.READY, "ready")
    monkeypatch.setattr(gateway, "known", Mock(return_value=ready))
    running.step(desk, MON)  # a message not taken fails no step
    work.assert_called_once()  # the rounds ran first, no message before them
    told = {note.what: note.words for note in running_notes.notes(tmp_path)}
    assert {"waited watch a", "waited watch b"} <= told.keys()
    assert "phone down" in told["waited watch a"]


def test_a_step_that_fails_tells_him_once_and_is_an_error_and_a_silent_gateway_is_his(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, post = _desk(tmp_path, IITU=DIP)
    for now in (MON, MON + timedelta(minutes=5)):  # the gateway hangs up in the day's check
        with pytest.raises(ConnectionError, match="hung up"):
            _step(monkeypatch, desk, now, [END], [])
    with pytest.raises(ValueError, match="does not read"):  # then it fails another way
        _step(monkeypatch, desk, MON + timedelta(minutes=10), [END], [("99", "1")])
    trouble, another = running_notes.notes(tmp_path)  # the first of each kind, that day
    assert trouble[:2] == (MON, "trouble Disconnected") and another.what == "trouble ValueError"
    assert "Disconnected: the gateway hung up" in trouble.words
    assert "(in desk.paper.receive)" in trouble.words  # a failure names the call it came from
    morning, *told = _told(post)  # the morning message still goes, and says no order would
    assert "not come back" in morning and told == [trouble.words, another.words]
    assert [check.found for check in clearance.checks(tmp_path)] == [None] * 3
    # one in his night is kept for the hour he wakes, and told then with the new day's first;
    # news a day old by then is not told
    night, door = _desk(tmp_path / "night", VUAG=WEEK)
    running_notes._note(
        night.root, MON - timedelta(hours=15), "recovered", "news a day old by then"
    )
    for now, told_by_then in ((MON.replace(hour=22, minute=30), 0), (MON + DAY, 3)):
        with pytest.raises(ConnectionError, match="hung up"):
            _step(monkeypatch, night, now, [END], [])
        assert door.call_count == told_by_then
    assert [words[:6] for words in _told(door)] == ["⛔ Desk", "A step", "A step"]
    # a gateway the desk cannot trust is an error too, told as one that did not say it is ready
    monkeypatch.setattr(paper, "dial", Mock(side_effect=paper.NotPaper("account 'U1' is live")))
    live, door = _desk(tmp_path / "live")
    with pytest.raises(paper.NotPaper):
        running.step(live, MON)
    morning, said = _told(door)
    assert "did not say it is ready: the desk's knock on it failed" in morning
    assert "NotPaper: account 'U1' is live" in said
    # a gateway from which nothing comes back: nothing is asked of it, and his line goes at any
    # hour, once from each hour he wakes to the next. In its own restart no knock is made
    dial = Mock(side_effect=ConnectionRefusedError)
    monkeypatch.setattr(paper, "dial", dial)
    silent, door = _desk(tmp_path / "silent", VUAG=WEEK)
    for hours, told_by_then in ((14, 1), (15, 1), (18, 1), (23, 3)):  # 23:05, 00:05, 03:05, 08:05
        running.step(silent, MON + timedelta(hours=hours))
        assert door.call_count == told_by_then
    his, again, morning = _told(door)
    assert his.startswith("The paper Gateway does not answer: its port is closed.")
    assert again == his and dial.call_count == 3
    assert "NOT ready" in morning and "would send NO order today" in _kept(silent.root)
    assert running_notes.notes(silent.root) == ()
    running.step(silent, MON.replace(hour=9, minute=30))  # no fill by 09:30 UK: he is told so
    assert _told(door)[-1] == messenger.NOT_TRADING
    sunday, bell = _desk(tmp_path / "sunday")  # his login's reminder waits for his waking hours
    running.step(sunday, MON.replace(day=15, hour=23, minute=30))
    assert _told(bell) == [his]
    running.step(sunday, MON.replace(day=15, hour=12))  # and goes in them
    assert _told(bell)[1].startswith("Sunday: the paper Gateway's weekly login is due")
    with pytest.raises(ValueError, match="the desk's day is kept in UTC"):  # before any asking
        running.step(silent, MON.astimezone(timezone(timedelta(hours=1))))
    (tmp_path / "silent" / running_notes.NOTES).write_text("not,the,record\n", "utf-8")
    with pytest.raises(ValueError, match="not the record of what the desk did"):
        running.step(silent, MON)
    # a drill of the kill switch that broke a promise is such a failure, and nothing but the
    # ledger comes before it: no check is run, so no order goes, and no record is made at the
    # day's end, when the step drills again. Yesterday's drill is not today's, nor is his pull
    broken, bell = _desk(tmp_path / "broken", IITU=DIP)
    book.turn(broken.root, Switch.DRILLED, MON - timedelta(days=1), "every promise kept")
    book.turn(broken.root, Switch.ON, MON, "his word")
    monkeypatch.setattr(Pretend, "cancel", lambda _: ())  # a broker that cancels nothing
    for now in (MON, SHUT):
        with pytest.raises(kill.Failed, match="was cancelled"):
            _step(monkeypatch, broken, now, [MADE, END])
    assert book.fills(broken.root) == (FILL,) and len(book.switch(broken.root)) == 2
    assert not (clearance.checks(broken.root) or day.records(broken.root))
    _, fill, failed, _, why = _told(bell)  # morning, fill, his line, evening, why no record
    assert why.endswith("a step of the desk failed")
    assert fill.startswith(
        "09:05 UK · IITU · bollinger_pullback · BUY · 26 shares · 37.55 · Bollinger"
    )
    assert fill.endswith("then the desk's own stop")
    assert "Failed: today's rehearsal of the kill switch did not pass, so the desk" in failed
    assert "NOT kept: the kill switch's drill at 2026-11-16 09:05 UTC broke: ['the ord" in failed


def test_the_days_rate_is_kept_at_its_first_record_and_later_steps_price_at_it(
    tmp_path: Path,
) -> None:
    later = {"GBP": Decimal(1), "USD": Decimal("0.5")}
    desk, _ = _desk(tmp_path, Mock(side_effect=[RATES, later]))
    first = book.rates_kept(tmp_path)
    assert first == {}
    one = desk.rates(MON.date())
    book.record_rates(tmp_path, MON.date(), one)
    two = desk.rates(MON.date())  #: a second step's fetch differs: the kept rate answers
    book.record_rates(tmp_path, MON.date(), two)
    assert one == two == RATES == {c: r for (_, c), r in book.rates_kept(tmp_path).items()}


def test_the_fixtures_buys_clear_twice_their_round_trip_cost() -> None:
    order = Order(ID, IITU, 26, Decimal(36), Decimal(1), Decimal("32.4"))
    assert not orders.thin(order, orders.expected_gain(DIP, order))


def test_a_line_the_check_names_is_refused_alone_and_every_other_line_trades(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """7 Dec 07:15, VHYG: one line's difference parks that line; a stranger's order stops all."""
    desk, _ = _desk(tmp_path)
    mine = "IITU: the desk's own stop resting at the broker is for 25, the desk's book 24"
    strange = f"IITU: an order resting at the broker to BUY 1, {clearance.NOT_OURS}"
    monkeypatch.setattr(running, "recover", lambda *_: ())
    for found, goes in (((mine,), True), ((mine, strange), False)):
        monkeypatch.setattr(clearance, "check", lambda *_, f=found: Mock(found=f))
        assert running._clean(desk, Mock(), LISTED, MON) is goes
    assert running_notes.notes(tmp_path)[0].words.startswith("The paper account differs")


def test_a_step_after_the_wake_owes_the_check_with_no_clock_of_the_gateways(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, _ = _desk(tmp_path)
    monkeypatch.setattr(listing, "read", lambda _, _door: LISTED)
    monkeypatch.setattr(gateway, "known", lambda *_, **__: running.UNASKED)
    monkeypatch.delattr(gateway, "_uk")
    saturday = MON - 2 * DAY
    running._work(desk, saturday.replace(hour=7, minute=30), None)  # noqa: SLF001
    assert not clearance.checks(tmp_path)
    _gateway(monkeypatch, [])  # the gateway is silent: the owed check goes to ask it
    with pytest.raises(ConnectionError):
        running._work(desk, saturday.replace(hour=9, minute=30), None)  # noqa: SLF001


def test_a_halt_whose_cancel_is_refused_names_the_refused_and_the_ended_and_the_drill_still_runs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, _ = _desk(tmp_path, IITU=FLAT_)
    now = datetime(2026, 12, 1, 8, 1, tzinfo=UTC)
    halt.call(tmp_path, now, "a crash", by=watch.WATCH, his=False)
    answer = Ended({}, ("a",), ("c",), "c: still working")
    monkeypatch.setattr(placing.Paper, "cancel_answer", Mock(return_value=answer))
    drill = Mock()
    monkeypatch.setattr(kill, "drill", drill)
    _step(monkeypatch, desk, now, [END], tp.EMPTY)
    (note,) = [n for n in running_notes.notes(tmp_path) if n.what == "halt cancel refused"]
    assert "refused ['c']" in note.words and "ended ['a']" in note.words
    drill.assert_called_once()


def _rising(desk: Desk, lines: Sequence[Line], on: datetime) -> None:
    """Each line's five-minute bars from 08:00 UTC of the day `on`, rising one per quarter hour."""
    start = on.replace(hour=8, minute=0)
    with writing(desk.hot) as round_:
        for line in lines:
            at = [start + n * timedelta(minutes=5) for n in range(48)]
            round_.five(line, [Five(t, *(Decimal(100 + n // 3),) * 4, 1) for n, t in enumerate(at)])


def _alarms(desk: Desk) -> list[str]:
    """The messages the desk's door was given that carry an RSI."""
    return [w for w in _told(desk.post) if "RSI" in w]


def test_each_rsi_alarm_is_told_once_in_market_hours_and_never_stops_a_trade(
    tmp_path: Path,
) -> None:
    """Each line's alarm goes once, none with the market shut, a refused one noted."""
    lines = [ln for ln in intraday.zoo_lines() if ln.venue == "LSE"][:2]
    now = venues.hours("LSE", date(2026, 12, 14)).open + timedelta(hours=4)  # 11:45 bar done
    desk, _ = _desk(tmp_path / "root")
    _rising(desk, lines, now)
    running._say(desk, now, running.UNASKED)
    told = _alarms(desk)
    assert len(told) == 1 and "London" in told[0]
    assert all(f"{ln.symbol} overbought" in told[0] for ln in lines)
    again, _ = _desk(tmp_path / "root")  # a restart: the delivery record is the memory
    running._say(again, now + timedelta(minutes=5), running.UNASKED)
    assert not _alarms(again)
    shut, _ = _desk(tmp_path / "shut")
    _rising(shut, lines, now - timedelta(days=1))
    running._say(shut, now - timedelta(days=1), running.UNASKED)  # a Sunday
    assert not _alarms(shut)
    refused, door = _desk(tmp_path / "refused")
    _rising(refused, lines, now)
    door.side_effect = messenger.Undelivered("door shut")
    running._say(refused, now, running.UNASKED)  # nor do the others: each waits
    assert any("RSI alarms were not told" in n.words for n in running_notes.notes(refused.root))


def test_an_order_test_leftover_is_cancelled_by_the_days_first_step_before_any_order(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """An order test's own resting stop is cancelled before the day's check, and said."""
    from desk import conformance_parts

    desk, _ = _desk(tmp_path / "desk", IITU=FLAT_)
    (tmp_path / clearance.BESIDE).mkdir()  # an order test has run here
    left = paper.Resting(
        "9", "7", "223", "DU0000001", "MU", "SELL", Decimal(1), "STP", "1",
        "20261113-conf6us-MU-stop", "PreSubmitted", Decimal(1), Decimal(90),
    )  # fmt: skip
    theirs = replace(left, number="8", client=str(paper.DESK))  # the desk's own: never touched
    account, events = [paper.Account((), (left, theirs))], list[str]()

    def cancel(_w: object, _s: object, numbers: list[str], door: paper.Door) -> dict[str, str]:
        events.append(f"cancel {door.client} {list(numbers)}")
        account[0] = paper.Account((), ())
        return dict.fromkeys(numbers, "Cancelled")

    def check(*_: object, **__: object) -> Check:
        events.append("check")
        raise RuntimeError("the step has reached its check: enough")

    monkeypatch.setattr(paper, "whole", lambda *_, **__: account[0])
    monkeypatch.setattr(conformance_parts, "cancel", cancel)
    monkeypatch.setattr(clearance, "check", check)
    kill.drill(desk.root, MON)
    with pytest.raises(RuntimeError, match="reached its check"):
        _step(monkeypatch, desk, MON, *[[END]] * 12)

    assert events == ["cancel 223 ['7']", "check"]
    assert "20261113-conf6us-MU-stop" in running_notes.notes(desk.root)[0].words


def test_a_begun_order_test_is_left_alone_and_a_failed_connection_stops_no_round(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A begun run's orders are left; a broker that will not answer is said, not raised."""
    desk_root, beside = tmp_path / "desk", tmp_path / clearance.BESIDE
    beside.mkdir()
    record = beside / f"trades-us-{MON:%Y%m%d-%H%M}.csv"
    conformance._noted(beside, record, Mock(), {}, lambda: MON, paper.Door(232))
    asked = Mock(side_effect=ConnectionError("326: client id in use"))
    monkeypatch.setattr(paper, "whole", asked)
    assert running_parts.order_test_leftovers(desk_root, MON) == [] and not asked.called
    said = running_parts.order_test_leftovers(desk_root, MON + DAY)
    assert said == ["the order tests' orders were not read: 326: client id in use"]


def test_shares_a_died_order_test_left_held_are_booked_to_its_own_book_by_the_desks_first_step(  # noqa: E501 the card names this check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """15-18 Dec: 486 NVDA and 1 VUSA held with no book: booked to the order test's book."""
    root, beside = tmp_path / "desk", tmp_path / clearance.BESIDE
    beside.mkdir()
    at, died = "2026-12-15T20:05:00+00:00", "20261214-zoo_conf4lse0857-VUSA"
    trail = [("order_id", "event", "at", "shares")]
    trail += [(f"20261214-{s}us2005-NVDA", "fill", at, "1") for s in ("conf1", "conf2", "zoo_conf4", "zoo_conf5")]  # fmt: skip # noqa: E501
    trail += [("20261214-conf3us2005-NVDA", "fill", at, n) for n in ("100", "100", "100", "186")]
    trail += [(died, "sent", at, ""), (died, "accepted", at, "")]
    with (beside / "order_times.csv").open("w", newline="", encoding="utf-8") as out:
        csv.writer(out).writerows(trail)
    held = (paper.Holding("DU1", "NVDA", "STK", "USD", Decimal(486)), paper.Holding("DU1", "VUSA", "STK", "GBP", Decimal(1)))  # fmt: skip # noqa: E501
    monkeypatch.setattr(paper, "whole", lambda *_, **__: paper.Account(held, ()))
    monkeypatch.setattr(
        running_parts, "_test_fills", lambda _r, _n, a, _g: ((), a)
    )  # the broker tells today's

    said = running_parts.order_test_leftovers(root, datetime(2026, 12, 21, 7, 15, tzinfo=UTC))

    assert book.positions(beside) == {"NVDA": 486, "VUSA": 1} and book.positions(root) == {}
    assert any("NVDA" in s and "486" in s for s in said) and any("VUSA" in s for s in said), said


def test_go_flat_called_before_the_days_first_check_sells_on_that_same_step(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, now, sold = _desk(tmp_path)[0], MON.replace(hour=9, minute=5), list[datetime]()

    def flat(r: Path, *a: Any, **_: Any) -> None:
        clearance.require(r, a[-1], "goflat", "IITU")  # refused: raises, and nothing is sold
        sold.append(a[-1])

    kill.drill(tmp_path, now)
    monkeypatch.setattr(paper, "whole", lambda *_, **__: paper.Account((), ()))
    (tmp_path / goflat.FLAG).touch()  # a check that raises must not hold back go flat's halt
    assert not goflat.called(tmp_path)  # the flag alone is no halt: only goflat.step calls one
    with monkeypatch.context() as broken, pytest.raises(OSError, match="no account"):
        broken.setattr(clearance, "check", Mock(side_effect=OSError("no account")))
        _step(broken, desk, now, *[[END]] * 12)
    assert goflat.called(tmp_path)
    monkeypatch.setattr("desk.goflat.step", flat)
    monkeypatch.setattr("desk.rounds._round", Mock())
    _step(monkeypatch, desk, now, *[[END]] * 12)
    assert sold == [now]
