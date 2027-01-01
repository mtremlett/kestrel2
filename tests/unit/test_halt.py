"""halt: a typed record, in force from the moment it is called until it is lifted and never
because time passed; said every day, louder by the day; and each morning's one list of every
blocker with the signals it blocked."""

from __future__ import annotations

from contextlib import suppress
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import book, goflat, halt, venues
from desk.book import Switch
from desk.broker import Crash, Fault, Pretend
from desk.halt import Blocked, Blocker, Halt
from desk.incidents.one_line_stops import _filled
from desk.lines import LINES, YARDSTICK, Line
from desk.orders import Order, Settings
from desk.store import Bar
from desk.store_parts import upto

MON, TUE, WED = (date(2025, 11, day) for day in (10, 11, 12))
NOW, LATER = (datetime(2025, 11, 10, hour, 30, tzinfo=UTC) for hour in (9, 15))

DROPPED = "a halt takes down a buy still working at the broker, and leaves every stop resting"
STORE_FAULTED = "a held line whose history faults is named once, the rest trade"
LOST = 5  #: the bars of a held line's history a timed-out read never brought


def test_a_halt_is_in_force_from_its_call_until_it_is_lifted_and_never_expires(
    tmp_path: Path,
) -> None:
    assert halt.kept(tmp_path) == halt.in_force(tmp_path) == halt.on(tmp_path, MON) == ()
    first = halt.call(tmp_path, NOW, "the market fell 5% today")
    second = halt.call(tmp_path, LATER, "his word")
    assert halt.kept(tmp_path) == halt.in_force(tmp_path) == (first, second)
    assert first == Halt(NOW, "the market fell 5% today") and first.lifted is None
    year = MON + timedelta(days=365)  #: no halt ends because time has passed
    both = (first, second)
    assert [halt.on(tmp_path, on) for on in (date(2025, 11, 9), MON, year)] == [(), both, both]
    assert halt.call(tmp_path, NOW, "the market fell 5% today") == first  #: the same halt
    assert halt.kept(tmp_path) == (first, second), "one halt called twice is kept twice"
    gone = halt.lift(tmp_path, first, datetime(2025, 11, 12, 7, tzinfo=UTC), "the market is calm")
    assert halt.in_force(tmp_path) == (second,) and halt.kept(tmp_path) == (gone, second)
    calm = (datetime(2025, 11, 12, 7, tzinfo=UTC), "the market is calm", halt.OPERATOR)
    assert gone.lifted == calm
    #: in force on the day it was lifted, whatever the hour, and on no day after
    still = [gone in halt.on(tmp_path, on) for on in (TUE, WED, year)]
    assert still == [True, True, False], "not in force on the day it was lifted, or after it"
    for which, at, why in (
        (first, LATER, "lifted already, as it stood"),
        (gone, LATER, "lifted already, as it stands"),
        (Halt(NOW, "his word"), LATER, "never called: another's moment, another's reason"),
        (second, NOW, "before it was called"),
        (second, datetime(2025, 11, 12, 7), "no zone"),
        (second, datetime(2025, 11, 12, 7, tzinfo=UTC), " "),
    ):
        with pytest.raises(ValueError, match="halt"):
            halt.lift(tmp_path, which, at, why)
    paris = timezone(timedelta(hours=1))
    for at, why in (
        (datetime(2025, 11, 13, 9), "no zone"),
        (datetime(2025, 11, 13, 9, tzinfo=paris), "not UTC"),
        (datetime(2025, 11, 13, 9, tzinfo=UTC), " "),
    ):
        with pytest.raises(ValueError, match="halt"):
            halt.call(tmp_path, at, why)
    assert halt.kept(tmp_path) == (gone, second), "a refused call or lift changed the record"
    #: no well-made halt is refused: one before the record's newest, one at another's moment,
    #: one called again once lifted; and of two at one moment each is lifted alone
    late = [halt.call(tmp_path, at, why) for at, why in ((NOW, "his word"), (NOW, first.why))]
    assert halt.in_force(tmp_path) == (second, *late) and len(halt.kept(tmp_path)) == 4
    halt.lift(tmp_path, late[0], LATER, "his word again")
    assert halt.in_force(tmp_path) == (second, late[1]), "the wrong halt lifted, or both"


def test_a_halt_says_who_called_it_and_is_lifted_only_by_who_may(tmp_path: Path) -> None:
    watch = "the crash watch"
    hand = halt.call(tmp_path, NOW, "his word")
    crash = halt.call(tmp_path, NOW, "the market fell 5%", by=watch, his=False)
    swan = halt.call(tmp_path, LATER, "the market fell 11%", by=watch)
    assert (hand.by, hand.his, swan.his) == (halt.OPERATOR, True, True)
    assert halt.kept(tmp_path) == halt.in_force(tmp_path) == (hand, crash, swan)
    assert hand.since == "called 2025-11-10 09:30 UTC: his word"
    assert crash.since == "called 2025-11-10 09:30 UTC by the crash watch: the market fell 5%"
    #: his own, one that is his alone, another part's, and nobody's
    for which, by in ((hand, watch), (swan, watch), (crash, "the keeper"), (crash, " ")):
        with pytest.raises(ValueError, match="may not lift the halt called 2025-11-10"):
            halt.lift(tmp_path, which, LATER, "calm again", by=by)
    assert halt.in_force(tmp_path) == (hand, crash, swan), "lifted by one who may not"
    ended = halt.lift(tmp_path, crash, LATER, "the day ended clear", by=watch)
    his = halt.lift(tmp_path, swan, LATER, "his word")  #: the operator lifts any halt
    assert halt.kept(tmp_path) == (hand, ended, his) and halt.in_force(tmp_path) == (hand,)
    #: and the record says who lifted each
    assert [h.lifted[2] for h in (ended, his) if h.lifted] == [watch, halt.OPERATOR]
    with pytest.raises(ValueError, match="halt"):
        halt.call(tmp_path, NOW, "called by nobody", by=" ")


def test_a_record_of_halts_that_cannot_be_read_is_an_error_and_never_no_halt(
    tmp_path: Path,
) -> None:
    halt.call(tmp_path, NOW, "his word")
    whole = (tmp_path / halt.HALTS).read_text("utf-8")
    stamp = "2025-11-10T09:30:00"
    for torn in (
        "",
        whole.split("\n", 1)[1],  #: its first line not the record's own names
        whole.replace("+00:00", ""),  #: a moment with no zone
        whole.replace("his word", " "),  #: no reason
        whole + f"{stamp}+00:00,x\n",  #: a row cut short
        whole.replace(",,", f",{stamp}+00:00,"),  #: lifted, and no reason given
        whole.replace(stamp, "2025-11-10 09:30:00"),  #: not as the desk writes a moment
        whole.replace("the operator alone", "anyone"),  #: lifted by nobody the desk knows
        whole.replace(",the operator,the operator alone", ""),  #: as kept before callers were
    ):
        (tmp_path / halt.HALTS).write_text(torn, "utf-8")
        for read in (halt.kept, halt.in_force):
            with pytest.raises(ValueError, match="halt"):
                read(tmp_path)
        with pytest.raises(ValueError, match="halt"):
            halt.on(tmp_path, MON)


class _Dies:
    """A row whose text cannot be written: the writer dies half way."""

    def __str__(self) -> str:
        raise RuntimeError("writer dies")


def test_the_halt_file_is_swapped_in_whole_under_its_lock_and_a_held_lock_is_named(
    tmp_path: Path,
) -> None:
    """Failure pattern 19: a reader holding the lock refuses a writer, naming the file, and the
    file stays whole; a write that dies half way leaves the old file whole, no part behind."""
    first = halt.call(tmp_path, NOW, "his word")
    path = tmp_path / halt.HALTS
    whole = path.read_text("utf-8")
    with halt._locked(path, write=False):
        assert halt.kept(tmp_path) == (first,), "readers share the lock"
        with pytest.raises(halt.Held, match="halts.csv"):
            halt.call(tmp_path, NOW + timedelta(hours=1), "another")
    assert path.read_text("utf-8") == whole, "a refused writer leaves the file whole"
    with halt._locked(path, write=True), pytest.raises(halt.Held, match="halts.csv"):
        halt.kept(tmp_path)
    second = halt.call(tmp_path, NOW + timedelta(hours=1), "another")
    assert halt.kept(tmp_path) == (first, second)
    whole = path.read_text("utf-8")
    with pytest.raises(RuntimeError, match="dies"):
        halt._keep(path, ("at", "why"), [(NOW, _Dies())])
    assert path.read_text("utf-8") == whole, "a crash mid-write leaves the old file whole"
    assert {*tmp_path.iterdir()} == {path, tmp_path / f"{halt.HALTS}.lock"}, "no part left"


def test_a_writer_beside_a_held_lock_is_refused_naming_the_file_and_the_halts_stay_whole(
    tmp_path: Path,
) -> None:
    """Failure pattern 19: with the lock held from outside, `call` raises Held naming halts.csv,
    the file's bytes are unchanged and no part file is left."""
    halt.call(tmp_path, NOW, "his word")
    path = tmp_path / halt.HALTS
    whole = path.read_bytes()
    with halt._locked(path, write=True), pytest.raises(halt.Held, match="halts.csv"):
        halt.call(tmp_path, NOW + timedelta(hours=1), "another")
    assert path.read_bytes() == whole
    assert {*tmp_path.iterdir()} == {path, tmp_path / f"{halt.HALTS}.lock"}


def test_a_part_file_another_writer_left_is_never_taken_and_the_record_is_written_whole(
    tmp_path: Path,
) -> None:
    """Failure pattern 19: a part file left by an older writer is never read or touched."""
    torn = "at,why\n2025-11-10T09:30:00+00:00,half"  #: another writer's, mid-write
    left = [tmp_path / name for name in ("halts.part", "halts.csv.part")]
    for part in left:
        part.write_text(torn, "utf-8")
    called = halt.call(tmp_path, NOW, "his word")
    assert halt.kept(tmp_path) == (called,), "the record is written whole, never their part"
    assert [part.read_text("utf-8") for part in left] == [torn, torn], "theirs is left as it was"
    lock = tmp_path / f"{halt.HALTS}.lock"
    assert {*tmp_path.iterdir()} == {tmp_path / halt.HALTS, lock, *left}, "no part of ours is left"


def test_while_a_halt_is_in_force_the_desk_says_so_every_day_and_louder_by_the_day(
    tmp_path: Path,
) -> None:
    assert halt.said(tmp_path, MON) is None
    halt.call(tmp_path, NOW, "the market fell 5% today")
    first = halt.said(tmp_path, MON)
    assert first is not None and all(
        part in first
        for part in ("HALT IN FORCE, day 1", "2025-11-10 09:30 UTC", "fell 5%", "buys nothing")
    )
    assert halt.said(tmp_path, date(2025, 11, 9)) is None, "said before it was called"
    days = [halt.said(tmp_path, MON + timedelta(days=n)) for n in range(40)]
    assert all(
        said is not None and f"HALT IN FORCE, day {n + 1}, " in said for n, said in enumerate(days)
    ), "a day on which the desk did not say so, or did not count the days"
    halt.call(tmp_path, LATER, "his word")
    both = str(halt.said(tmp_path, TUE))
    assert both.count("HALT IN FORCE, day 2") == 2 and "his word" in both and "fell 5%" in both
    one, two = halt.in_force(tmp_path)
    halt.lift(tmp_path, one, datetime(2025, 11, 12, 7, tzinfo=UTC), "the market is calm")
    assert "HALT IN FORCE" in str(halt.said(tmp_path, TUE)), "the day before it was lifted"
    lifted = str(halt.said(tmp_path, WED))  #: the day it is lifted the desk says that too
    assert "HALT LIFTED at 2025-11-12 07:00 UTC (the market is calm)" in lifted
    assert lifted.count("HALT IN FORCE, day 3") == 1 and "his word" in lifted
    halt.lift(tmp_path, two, datetime(2025, 11, 12, 8, tzinfo=UTC), "his word again")
    assert "IN FORCE" not in str(halt.said(tmp_path, WED))
    assert halt.said(tmp_path, date(2025, 11, 13)) is None, "said after every halt was lifted"


def test_each_morning_one_list_names_every_blocker_and_every_signal_it_blocked(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="2025-11-10"):  #: no list is not a morning with none
        halt.morning(tmp_path, MON)
    assert halt.stopped(tmp_path, MON) is None, "orders never sent is not none stopped"
    held = Blocked("20251110-bollinger-A", Blocker.HALT, 0, "not sent, a halt is in force")
    part = Blocked("20251110-rsi-B", Blocker.BROKER, 5, "5 of 10, filled in part")
    late = Blocked("C", Blocker.UNREAD, 0, "C: no bar for the session before")
    halt.note(tmp_path, MON, [late])
    halt.note(tmp_path, MON, [held, part, Blocked("20251110-rsi-C", Blocker.KILL, 0, "the same")])
    halt.note(tmp_path, TUE, [])
    listed = halt.morning(tmp_path, MON)
    assert list(listed) == list(Blocker), "a blocker left off the list"
    assert listed[Blocker.HALT] == (held,) and listed[Blocker.BROKER] == (part,)
    assert [len(blocked) for blocked in listed.values()] == [1, 1, 1, 0, 0, 0, 1, 0]
    assert halt.stopped(tmp_path, MON) == 2, "what the switch and a halt refused, not counted"
    assert not any(halt.morning(tmp_path, TUE).values()), "another morning's signals listed"
    #: the morning run again: one answered whole leaves the list, one answered again is listed
    #: once, as its last answer, and what is not answered again stays as it was
    again = replace(part, filled=7)
    halt.note(tmp_path, MON, [again], [held.order_id, "an order never listed"])
    assert [*halt.morning(tmp_path, MON).values()][:3] == [(late,), (listed[Blocker.KILL][0],), ()]
    assert (
        halt.morning(tmp_path, MON)[Blocker.BROKER] == (again,) and halt.stopped(tmp_path, MON) == 1
    )
    path = next((tmp_path / halt.BLOCKED).glob("2025-11-10*.csv"))
    path.write_text(path.read_text("utf-8").replace("BROKER", "WEATHER"), "utf-8")
    for read in (halt.morning, halt.stopped):
        with pytest.raises(ValueError, match="blocker"):
            read(tmp_path, MON)
    with pytest.raises(ValueError, match="blocker"):  #: nor is anything added to such a list
        halt.note(tmp_path, MON, [held])


def test_a_halt_cancels_working_buys_keeps_stops_and_go_flat_sells_nothing_under_the_kill_switch(
    tmp_path: Path,
) -> None:
    held, working = (replace(LINES[n], suspended=frozenset()) for n in (0, 1))
    bar = Bar(NOW.date(), Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1)
    broker = Pretend({held: (bar,), working: (bar,)}, {working.symbol: Fault.STRAND})
    room, broker_day = Settings(Decimal(10_000)), NOW.date()
    broker.open(broker_day)

    def buy(line: Line) -> Order:
        return Order(f"buy-{line.symbol}", line, 10, Decimal(50), Decimal(1), Decimal(45))

    book.send(tmp_path, broker, buy(held), room)
    with suppress(Crash):  #: the desk dies with the second buy left working
        book.send(tmp_path, broker, buy(working), room)
    assert broker.working() == ("buy-2MU",)
    said = halt.stop(tmp_path, broker, NOW, "the market fell 5%")
    assert said.halt in halt.in_force(tmp_path) and said.cancelled == ("buy-2MU",)
    assert broker.working() == () and broker.stops() == ((held.symbol, 10),)
    assert "buy-2MU" in said.words() and "stops" in said.words()
    assert halt.stop(tmp_path, broker, NOW, "the market fell 5%").cancelled == ()
    #: go flat under the kill switch sells nothing and says so
    book.turn(tmp_path, Switch.ON, NOW, "his word")
    (tmp_path / goflat.FLAG).write_text("", "utf-8")
    answers = goflat.step(tmp_path, broker, room, NOW)
    assert broker.holdings() == ((held.symbol, 10),) and "kill switch" in " ".join(answers)


def test_his_typed_command_lifts_every_halt_in_force_in_his_words(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """R-MONEY-19, R-MONEY-27: `python -m desk.halt <records folder> call|lift "<why>"`."""
    ahead = LATER + timedelta(hours=1)  #: called after his clock: lifted at its own moment
    for at, why, alone in ((NOW, "fell 11%", True), (NOW, "fell 5%", False), (ahead, "5%", False)):
        halt.call(tmp_path, at, why, by="the crash watch", his=alone)
    folder, clock = str(tmp_path), lambda: LATER
    assert halt.main([folder, "lift", "read the market"], clock) == 0
    assert halt.in_force(tmp_path) == ()
    lifted = [h.lifted for h in halt.kept(tmp_path)]
    assert lifted == [(at, "read the market", halt.OPERATOR) for at in (LATER, LATER, ahead)]
    said = capsys.readouterr().out
    assert said.count("HALT LIFTED at 2025-11-10 15:30 UTC (read the market)") == 2
    assert f"Halts in force now in {tmp_path}: 0." in said
    assert halt.main([folder, "call", "his word"], clock) == 0
    (his,) = halt.in_force(tmp_path)
    assert (his.at, his.why, his.by, his.his) == (LATER, "his word", halt.OPERATOR, True)
    said = capsys.readouterr().out
    assert "HALT IN FORCE, day 1" in said and f"{tmp_path}: 1; {his.since}." in said
    (tmp_path / "home").mkdir()  #: a folder, never the desk's records: never guessed to be
    for argv, named in (
        ([folder, "lift", " "], "lift: no reason"),
        ([folder, "pause", "his word"], "'pause'"),
        ([str(tmp_path / "home"), "call", "his word"], "home"),
        ([folder, "call"], "usage"),
    ):
        with pytest.raises(SystemExit, match=named):
            halt.main(argv, clock)
    assert halt.in_force(tmp_path) == (his,) and [*(tmp_path / "home").iterdir()] == []


def test_a_days_blocked_list_is_kept_while_another_program_holds_it_open_and_reads_as_it_did(
    tmp_path: Path,
) -> None:
    held = Blocked("20251110-bollinger-A", Blocker.HALT, 0, "not sent, a halt is in force")
    part = Blocked("20251110-rsi-B", Blocker.BROKER, 5, "5 of 10, filled in part")
    path = tmp_path / halt.BLOCKED / "2025-11-10.csv"
    path.parent.mkdir()
    path.write_bytes(b"order_id,blocker,filled,reason\r\nA,HALT,0,old\r\nB,KILL,0,old\r\n")
    with path.open("rb"):  #: another program has the list open while the answers are kept
        halt.note(tmp_path, MON, [held, part])
        halt.note(tmp_path, MON, [replace(part, filled=7)], ["A"])
    found = halt.morning(tmp_path, MON)
    assert [b.order_id for b in found[Blocker.HALT]] == [held.order_id]
    assert [b.order_id for b in found[Blocker.KILL]] == ["B"]
    assert found[Blocker.BROKER] == (replace(part, filled=7),)
    assert not list(path.parent.glob("*.part")), "the list was swapped in whole"
    with path.open("a", encoding="utf-8") as out:
        out.write("C,HALT,0,not sen")  #: a crash mid-row
    with pytest.raises(ValueError, match="C,HALT,0,not sen.*cut short"):
        halt.stopped(tmp_path, MON)
    with pytest.raises(ValueError, match="cut short"):  #: and no row is run on to it
        halt.note(tmp_path, MON, [held])


def dropped(life: Any, on: date) -> None:
    """The halt must cancel the working buy by its id and leave the stops resting; the day then
    runs, no order left."""
    held = book.positions(life.desk)
    line = next(x for x in sorted(life.market, key=lambda x: x.symbol) if x.symbol not in held)
    price = life.market[line][-1].close
    order = Order(f"drop-{line.symbol}", line, 1, price, life.rates[line.currency], price / 2)
    life.pretend._working[order.order_id] = order  # a buy the world's broker holds
    stops, at = life.pretend.stops(), datetime.combine(on, time(7), UTC)
    stopped = halt.stop(life.desk, life.pretend, at, "SimCity halts a working buy")
    life.promise(DROPPED, stopped.cancelled == (order.order_id,) and life.pretend.stops() == stops)
    halt.lift(life.desk, stopped.halt, at, "SimCity lifts it")
    life.live(on)


def _symbol(order_id: str) -> str:
    """The line an order id, its one re-send or its stop is for."""
    return order_id.removesuffix("-stop").removesuffix("-r1").rsplit("-", 1)[-1]


def _money(life: Any, symbol: str) -> tuple[object, ...]:
    """What the broker holds of the line and the stops it rests for it, each side's."""
    broker = life.pretend
    stops = (broker.resting_stops(zoo).get(symbol) for zoo in (False, True))
    return dict(broker.holdings()).get(symbol), *stops


def _faulted(life: Any, line: Line, on: date) -> Any:
    """The day lived with the line's history cut (an even seed) or the line gone from LINES (an
    odd one); then put back."""
    market, whole = life.market, life.market[line]
    at = upto(whole, on) - 1  #: the day's own bar, whose open is the live price
    if life.seed % 2:
        life.market = {x: bars for x, bars in market.items() if x != line}
    else:
        life.market = {**market, line: (*whole[: at - LOST], *whole[at:])}  #: the read timed out
    try:
        return life.live(on)
    finally:
        life.market = market


def one_line_store(life: Any, on: date) -> str | bool:
    """One night's fault in one held line's store. Returns the line hurt; False when no held line
    has the day's bar, or no other order was sent: the night stays owed, never judged empty.
    Promised: the day was not stopped, the line is named once on the morning's list, its shares
    and stops are as they were with no order sent for it, and every other order sent (or its one
    re-send) had its fill or, met by the world's own broker fault, is named on the list too."""
    held, broker = book.positions(life.desk), life.pretend
    mine = [
        x
        for x in life.begun(on)
        if x.symbol in held
        and x != YARDSTICK
        and venues.sessions(x.venue, on, on)
        and (n := upto(life.market[x], on)) > LOST + 1  #: a bar before the cut stays
        and life.market[x][n - 1].day == on
    ]
    if not mine:
        life.live(on)
        return False
    line: Line = life.rng.choice(mine)
    money, seen = _money(life, line.symbol), len(broker.submitted())
    record = _faulted(life, line, on)
    sent = {i.removesuffix("-r1") for i in broker.submitted()[seen:]}
    others = {i for i in sent if _symbol(i) != line.symbol}
    if not others:
        return False
    listed = [
        b.order_id.removesuffix("-r1") for x in halt.morning(life.desk, on).values() for b in x
    ]
    named = sum(_symbol(i) == line.symbol for i in listed)
    untouched = _money(life, line.symbol) == money and others == sent
    traded = all(_filled(broker, i) or i in listed for i in others)
    life.promise(STORE_FAULTED, record.stopped == 0 and named == 1 and untouched and traded)
    return line.symbol
