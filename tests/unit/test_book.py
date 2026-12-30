"""book: every order sent once, its fills written under the broker's ids, and the book, which
the gate reads, built from every fill. Scene 4 holds the gate's refusal and a crash's restart."""

from __future__ import annotations

import csv
from collections.abc import Callable, Iterable
from dataclasses import astuple, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import IO, Any
from unittest.mock import Mock

import pytest

from desk import book, book_fills, book_parts, book_parts2, halt, orders, paper, placing
from desk.broker import Broker, Crash, Disconnected, Fault, Fill, Pretend
from desk.halt import Blocker, Stopped
from desk.lines import STAMP_DUTY, Line
from desk.orders import Charges, Order, Refused, Sale, Settings
from desk.store import Bar

A, MON, TUE = Line("A", "LSE", "GBP", 1), date(2025, 11, 10), date(2025, 11, 11)
SIX, ROOM = (
    (A, *(Line(symbol, "LSE", "GBP", 1) for symbol in "BCDEF")),
    Settings(Decimal(10_000), lines=orders.REAL_MONEY_LINES),
)


def _bar(day: date, low: int) -> Bar:
    return Bar(day, Decimal(50), Decimal(51), Decimal(low), Decimal(51), 1)


WEEK = {line: (_bar(MON, 49), _bar(TUE, 44 if line == A else 49)) for line in SIX}  #: A's stop: 45


def _send(root: Path, broker: Broker, name: str = "o-1", line: Line = A, n: int = 10) -> book.Sent:
    return book.send(root, broker, Order(name, line, n, *map(Decimal, (50, 1, 45))), ROOM)


def test_an_order_the_broker_already_has_is_recorded_not_judged_again(tmp_path: Path) -> None:
    broker = Pretend(WEEK, {"A": Fault.CRASH})
    broker.open(MON)
    with pytest.raises(Crash):
        _send(tmp_path, broker)
    order = Order("o-1", A, 10, *map(Decimal, (50, 1, 45)))
    broker.inject("B", 1)  #: nor refused while the books differ: the broker has it
    assert book.send(tmp_path, broker, order, Settings(Decimal(1))).filled == 10, "fills unwritten"


@pytest.mark.parametrize("fault", [None, Fault.REJECT, Fault.PARTIAL, Fault.DISCONNECT])
def test_an_order_is_sent_once_its_fault_stated_and_only_a_lost_one_sent_again(
    tmp_path: Path, fault: Fault | None
) -> None:
    broker = Pretend(WEEK, {} if fault is None else {"A": fault})
    broker.open(MON)
    sent = _send(tmp_path, broker)
    assert (sent.reason is None) == (fault is None) == (sent.blocker is None)
    assert sent.reason is None or ("o-1" in sent.reason and sent.blocker is Blocker.BROKER)
    assert sent.filled == {None: 10, Fault.PARTIAL: 5}.get(fault, 0)
    assert len(broker.submitted()) == (fault is not Fault.DISCONNECT)
    assert book.fills(tmp_path) == broker.fills()
    again = [_send(tmp_path, broker), _send(tmp_path, broker, "o-2"), _send(tmp_path, broker)]
    assert broker.submitted() == ("o-1", "o-2"), "an order the broker had was sent twice"
    lost = fault is Fault.DISCONNECT
    assert again[0] == again[2] == (book.Sent("o-1", 10, None) if lost else sent)
    assert book.fills(tmp_path) == broker.fills() and again[1].filled == 10


def test_each_order_sent_keeps_once_how_its_size_came_to_be(tmp_path: Path) -> None:
    """SIZ-01: the breakdown of a size is kept beside the order, once however often it is asked."""
    broker = Pretend(WEEK, {})
    broker.open(MON)
    [_send(tmp_path, broker) for _ in range(2)]
    with (tmp_path / "sizes.csv").open(newline="", encoding="utf-8") as rows:
        (row,) = csv.DictReader(rows)
    cost = orders.pennies(orders.cost(Order("o-1", A, 10, *map(Decimal, (50, 1, 45)))))
    assert row.pop("order_id") == "o-1" and Decimal(row.pop("cost")) == cost
    assert [Decimal(v) for v in row.values()] == [10, 50, 1, 45, 50, 50]  #: ... at_risk, counted


def test_a_buys_size_row_keeps_the_live_price_its_shares_were_counted_at(tmp_path: Path) -> None:
    """R-RUNNER-535: a size row keeps the dearer of signal and live price it was counted at."""
    for n, m in (("o-1", Decimal("50.03")), ("o-2", Decimal("49.9")), ("o-3", None)):
        book_parts2.keep_size(tmp_path, Order(n, A, 10, *map(Decimal, (50, 1, 45)), market=m))
    with (tmp_path / book_parts2.SIZE_FILE).open(newline="", encoding="utf-8") as kept:
        counted = {row["order_id"]: row["counted"] for row in csv.DictReader(kept)}
    assert counted == {"o-1": "50.03", "o-2": "50", "o-3": "50"}


def test_the_book_is_every_fill_the_broker_made_and_the_gate_reads_it(tmp_path: Path) -> None:
    broker = Pretend(WEEK, {"E": Fault.CRASH})  #: E's fill is the broker's, not yet the desk's
    broker.open(MON)
    book.record_rates(tmp_path, MON, {"GBP": Decimal(1)})
    for n, line in enumerate(SIX[:4]):
        _send(tmp_path, broker, f"o-{n}", line)
    with pytest.raises(Crash):
        _send(tmp_path, broker, "o-4", SIX[4])
    with pytest.raises(Refused, match="5 holdings already"):
        _send(tmp_path, broker, "o-5", SIX[5])
    with pytest.raises(Refused, match="a fifth"):  #: 40 shares of A at 50, and 3 commission
        _send(tmp_path, broker, "o-6", n=30)
    broker.open(TUE)  #: A's stop sells it: a sale in no order's answer
    book.record_rates(tmp_path, TUE, {"GBP": Decimal(1)})
    assert _send(tmp_path, broker, "o-7").filled == 10, "a line its stop sold still held"
    assert book.positions(tmp_path) == {s: 10 for s in "BCDE"}, "the day's own stop unwritten"
    _send(tmp_path, broker, "o-8", SIX[5])
    broker.inject("A", 7)
    book.collect(tmp_path, broker)
    assert book.fills(tmp_path) == broker.fills(), "a fill missed, or written twice"
    assert book.positions(tmp_path) == {s: 10 for s in "BCDEF"}, "a book not built from fills"
    (tmp_path / book.LEDGER).write_text(
        ",".join(book.COLUMNS) + "\nX,o,A,-1,5,2025-11-10\n", "utf-8"
    )
    #: a line sold short is held at none, never a ValueError that stops every line (8 Dec, MSTR):
    #: its shortfall kept in the sum, for the day to name and park that line alone (day.short)
    assert (book.positions(tmp_path), book.summed(tmp_path)) == ({}, {"A": -1})


def test_a_buy_past_three_percent_open_risk_never_reaches_the_broker(tmp_path: Path) -> None:
    broker = Pretend(WEEK, {})
    broker.open(MON)

    def buy(name: str, line: Line, stop: int) -> book.Sent:
        order = Order(name, line, 10, Decimal(50), Decimal(1), Decimal(stop))
        return book.send(tmp_path, broker, order, ROOM)

    for n, line in enumerate(SIX[:3]):  #: 10 x (50 - 43): 70 pounds at risk each, 210 in all
        buy(f"o-{n}", line, 43)
    with pytest.raises(Stopped, match="310 pounds of open risk, over 3%"):  #: 100 more
        buy("o-3", SIX[3], 40)
    assert broker.submitted() == ("o-0", "o-1", "o-2"), "a buy past the cap reached the broker"
    assert buy("o-4", SIX[3], 45).filled == 10, "a buy within the cap (260 pounds) refused"


def test_the_ledger_is_opened_once_until_it_is_written_never_twice_a_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """SimCity asks for the fills some forty times a simulated day: a ledger of 2,000 is opened
    once until it is written, by the desk or anyone else (the deep run's 7200 s, 22 Nov 22:37)."""
    planted = [Fill(f"x-{n}", f"o-{n}", "A", 1, Decimal(50), MON) for n in range(2000)]
    book_parts.keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, planted)])
    log, was = list[str](), Path.open
    monkeypatch.setattr(Path, "open", lambda *a, **k: log.__iadd__([a[0].name]) and was(*a, **k))
    assert all(book.fills(tmp_path) == tuple(planted) for _ in range(40))
    assert log.count(book.LEDGER) == 1, f"{log.count(book.LEDGER)} opens for 40 asks"
    book._record(tmp_path, [replace(planted[0], execution_id="y-0")])
    #: the desk's own fill is added, its reading grown by it (book_parts.add): never opened again
    assert len(book.fills(tmp_path)) == 2001 and log.count(book.LEDGER) == 1, "its write unseen"
    book_parts.keep(tmp_path / book.LEDGER, [book.COLUMNS, astuple(planted[1])])
    assert book.fills(tmp_path) == (planted[1],) and log.count(book.LEDGER) == 2, "another's"


def test_a_record_added_to_is_read_as_if_read_whole_and_one_of_another_header_is_not_added_to(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A FILE THE DESK ADDS ROWS TO (book_parts.add) keeps its reading grown by the rows alone
    (a Rows), the very reading the file read whole gives; any other reading of it is read again."""
    path, header = tmp_path / "kept.csv", ("name", "words")
    rows = book_parts.Rows(lambda r: tuple(map(tuple, r)), lambda k, r: (*k, *map(tuple, r)))

    def size(kept: Path) -> int:
        return len(kept.read_bytes())

    assert book_parts.add(path, header, [("a", "plain")]), "none yet is written with its header"
    log, was = list[str](), Path.open
    monkeypatch.setattr(Path, "open", lambda *a, **k: log.__iadd__([a[0].name]) and was(*a, **k))
    assert book_parts.read_once(path, rows) == (header, ("a", "plain")) and log == ["kept.csv"]
    assert book_parts.read_once(path, size) == len(path.read_bytes())
    for more in ([("b", 'a "quoted", comma')], [("c", "two\nlines"), ("d", "")], []):
        assert book_parts.add(path, header, more)
        opened = len(log)
        assert book_parts.read_once(path, rows) == rows(path), f"grown is not read whole: {more}"
        assert len(log) == opened + 1, "the grown reading was read again: only the whole was"
        assert book_parts.read_once(path, size) == len(path.read_bytes()), "another's kept"
    before = path.read_bytes()
    assert not book_parts.add(path, ("other", "header"), [("e", "x")]), "added under another"
    assert path.read_bytes() == before and len(book_parts.read_once(path, rows)) == 5
    #: a ledger another hand wrote with its last row unended (blind review, 27 Nov): added to, the
    #: new fill would run on into it; it is written whole instead, and reads whole
    ledger = tmp_path / book.LEDGER
    CRLF = bytes([13, 10])
    ledger.write_bytes(",".join(book.COLUMNS).encode() + CRLF + b"C1.01,o1,A,25,171.5,2025-11-10")
    book._record(tmp_path, [Fill("C2.01", "o2", "A", 5, Decimal(1), TUE)])
    assert book_parts.read_once(ledger, book_parts2._APART)[0] == book_parts2._APART(ledger)[0]
    assert [f.execution_id for f in book.fills(tmp_path)] == ["C1.01", "C2.01"], "run on"


def test_the_zoo_side_reads_the_fills_once_a_buy_never_once_a_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The side figure of a buy over 300 held lines asks for the fills once (pattern 26)."""
    names = [f"L{n}" for n in range(300)]
    ids = ("d-zoo_a-1", "d-rule-1")
    planted = [Fill(f"x-{n}", ids[n % 2], s, 1, Decimal(5), MON) for n, s in enumerate(names)]
    book_parts.keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, planted)])
    asked, real = list[int](), book.fills

    def counted(root: Path) -> tuple[Fill, ...]:
        asked.append(1)
        return real(root)

    monkeypatch.setattr(book_fills, "fills", counted)
    mine = book.side(tmp_path, dict.fromkeys(names, 1), "d-rule-2")
    assert len(mine) == 150 and len(asked) == 1, f"{len(asked)} reads of the fills, not one"


def test_a_desk_that_died_mid_send_has_what_it_left_working_cancelled_before_it_sends_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    broker, asked = Pretend(WEEK, {"E": Fault.STRAND, "F": Fault.DISCONNECT}), list[int]()
    cancel = broker.cancel

    def counted() -> tuple[str, ...]:
        asked.append(1)
        if len(asked) == 1:
            raise ConnectionError("the broker does not answer")
        return cancel()

    monkeypatch.setattr(broker, "cancel", counted)
    broker.open(MON)
    for n, line in enumerate(SIX[:4]):
        _send(tmp_path, broker, f"o-{n}", line)
    with pytest.raises(Crash):  #: the broker has o-4, unfilled, and the desk has no answer
        _send(tmp_path, broker, "o-4", SIX[4])
    assert not asked, "a cancel asked of the broker by a desk that had every answer"
    with pytest.raises(ConnectionError):  #: it cannot cancel: nothing goes, and it is asked again
        _send(tmp_path, broker, "o-5", SIX[5])
    assert broker.working() == ("o-4",) and "o-5" not in broker.submitted(), "sent regardless"
    assert _send(tmp_path, broker, "o-5", SIX[5]).filled == 0, "F's connection drops once"
    assert (tmp_path / book.GOING).exists(), "a lost connection: received or not is unknown"
    assert _send(tmp_path, broker, "o-5", SIX[5]).filled == 10, "the fifth line, E's never bought"
    assert len(asked) == 3, "the lost send's note is settled by a cancel before the next send"
    with pytest.raises(Stopped, match="holdings"):  #: R-RUNNER-391: o-4, the desk's own cancel,
        _send(tmp_path, broker, "o-4", SIX[4])  #: goes again as o-4-r1, through the same gate
    assert broker.submitted().count("o-4") == 1 and "o-4-r1" not in broker.submitted()
    broker._faults["A"] = Fault.STRAND  #: it dies again, as it sends A's sale: started again,
    with pytest.raises(Crash):  #: the sale is cancelled, or it would sell what A's stop has sold
        book.send(tmp_path, broker, Sale("s-1", A, 10), ROOM)
    sold = book.send(tmp_path, broker, Sale("s-1", A, 10), ROOM)  #: the desk's own cancel: -r1
    assert (sold.order_id, sold.filled) == ("s-1-r1", 10)
    broker.open(TUE)  #: E's next market, and A's stop sells: no sixth line, and A not sold short
    book.collect(tmp_path, broker)
    assert book.positions(tmp_path) == {s: 10 for s in "BCDF"}, "the order a dead desk left filled"
    monkeypatch.setattr(broker, "place", Mock(side_effect=Refused("the door's own word")))
    with pytest.raises(Refused, match="the door's own word"):  #: it sent nothing: no death
        _send(tmp_path, broker, "o-6")
    assert {p.name for p in tmp_path.iterdir()} == {
        book.LEDGER,
        book.STOPS,
        book.CANCELS,
        book_parts2.SIZE_FILE,
    }, "a note left"


def test_while_the_book_is_not_the_brokers_nothing_is_bought_and_no_such_line_sold(
    tmp_path: Path,
) -> None:
    broker = Pretend(WEEK, {})
    broker.open(MON)
    for n, line in enumerate(SIX[:3]):
        _send(tmp_path, broker, f"o-{n}", line)
    assert book.reconcile(tmp_path, broker) == ()
    broker.inject("E", 7)  #: bought by hand, and three more of A
    broker.inject("A", 3)
    assert book.reconcile(tmp_path, broker) == ("A", "E")
    with pytest.raises(Refused, match=r"o-3: .*\['A', 'E'\]"):
        _send(tmp_path, broker, "o-3", A)  #: a line that differs is refused, the others trade
    assert _send(tmp_path, broker, "o-9", SIX[3]).filled == 10, "D agrees: one line never stops all"
    with pytest.raises(Refused, match="s-0: .*not the broker's"):
        book.send(tmp_path, broker, Sale("s-0", A, 10), ROOM)
    assert book.send(tmp_path, broker, Sale("s-1", SIX[1], 10), ROOM).filled == 10, "B agrees"
    assert broker.submitted() == ("o-0", "o-1", "o-2", "o-9", "s-1"), "sent while the books differ"
    broker.inject("E", -7)
    broker.inject("A", -3)
    assert _send(tmp_path, broker, "o-3", SIX[5], 1).filled == 1, "the books agree again"
    broker.open(TUE)  #: A's stop sells it: the ledger learns of it before the books are compared
    assert book.reconcile(tmp_path, broker) == () and "A" not in book.positions(tmp_path)
    broker.cancel_stop("C")
    assert book.reconcile(tmp_path, broker) == ("C",), "a held line with no stop resting"
    with pytest.raises(Refused, match=r"o-4: .*\['C'\]"):
        _send(tmp_path, broker, "o-4", SIX[2])
    assert book.send(tmp_path, broker, Sale("s-2", SIX[2], 10), ROOM).filled == 10, "unprotected"
    broker.inject("D", -1)  #: all of D sold by hand and its stop cancelled: only the book has it
    broker.cancel_stop("D")
    assert book.reconcile(tmp_path, broker) == ("D",)
    with pytest.raises(Refused, match="s-3"):
        book.send(tmp_path, broker, Sale("s-3", SIX[3], 1), ROOM)
    broker.place(Order("x-1", SIX[5], 10, *map(Decimal, (50, 1, 45))))
    broker.cancel_stop("F")
    broker.place(Order("x-2", SIX[5], 5, *map(Decimal, (50, 1, 45))))  #: F's stop: 5 of its 15
    assert book.reconcile(tmp_path, broker) == ("D", "F"), "a stop for fewer shares than held"
    for line in SIX:
        broker.inject(line.symbol, 1)
    assert book.reconcile(tmp_path, broker) == tuple("ABCDEF"), "named in no order"


def test_while_the_kill_switch_is_on_nothing_is_sent_and_every_refusal_says_why(
    tmp_path: Path,
) -> None:
    broker = Pretend(WEEK, {"B": Fault.CRASH})
    broker.open(MON)
    _send(tmp_path, broker)
    with pytest.raises(Crash):  #: the broker has o-2 and the desk has no answer yet
        _send(tmp_path, broker, "o-2", SIX[1])
    at = datetime(2025, 11, 10, 9, 30, tzinfo=UTC)
    book.turn(tmp_path, book.Switch.DRILLED, at, "a drill is not a pull")
    assert book.killed(tmp_path) is None
    book.turn(tmp_path, book.Switch.ON, at, "his word")
    book.turn(tmp_path, book.Switch.DRILLED, at, "nor is it a release")
    for order in (Order("o-3", SIX[2], 10, *map(Decimal, (50, 1, 45))), Sale("s-1", A, 10)):
        with pytest.raises(Refused, match=f"{order.order_id}: .*kill switch.*09:30 UTC: his word"):
            book.send(tmp_path, broker, order, ROOM)
    assert broker.submitted() == ("o-1", "o-2"), "sent while the kill switch was on"
    assert _send(tmp_path, broker, "o-2", SIX[1]).filled == 10, "what the broker did, unrecorded"
    broker.open(TUE)  #: A's stop sells: the ledger still learns of it
    book.collect(tmp_path, broker)
    assert book.positions(tmp_path) == {"B": 10}
    book.turn(tmp_path, book.Switch.OFF, at, "his word again")
    assert _send(tmp_path, broker, "o-3", SIX[2]).filled == 10, "off, and still nothing sent"
    assert [(to.value, why) for when, to, why in book.switch(tmp_path) if when == at] == [
        ("drilled", "a drill is not a pull"),
        ("on", "his word"),
        ("drilled", "nor is it a release"),
        ("off", "his word again"),
    ], "the record does not read back as it was written"
    for when, why in ((datetime(2025, 11, 10, 9, 30), "no zone"), (at, " ")):
        with pytest.raises(ValueError, match="kill switch"):
            book.turn(tmp_path, book.Switch.ON, when, why)
    door = Account(broker)  #: pulled while the broker is answering the send path
    door.between.append(lambda: book.turn(tmp_path, book.Switch.ON, at, "as it answered"))
    with pytest.raises(Refused, match="o-4: .*kill switch.*as it answered"):
        _send(tmp_path, door, "o-4", SIX[3])
    assert broker.submitted() == ("o-1", "o-2", "o-3"), "sent after the switch was pulled"
    stamp = "2025-11-10T09:30:00"
    for torn in ("", f"{stamp}+00:00,on,x\n", f"at,turn,why\n{stamp},on,x\n", "at,turn,why\n\n"):
        (tmp_path / book.SWITCH).write_text(torn, "utf-8")
        with pytest.raises(ValueError):  #: a record that cannot be read never reads as off
            _send(tmp_path, broker, "o-4", SIX[3])


def test_while_a_halt_is_in_force_no_buy_is_sent_a_sale_goes_and_a_refusal_names_its_blocker(
    tmp_path: Path,
) -> None:
    broker, at = Pretend(WEEK, {}), datetime(2025, 11, 10, 9, 30, tzinfo=UTC)
    broker.open(MON)
    _send(tmp_path, broker)
    halt.call(tmp_path, at, "the market fell 5%")
    halt.call(tmp_path, at + timedelta(hours=1), "his word")  #: every halt in force is named
    words = "o-2: not sent, a halt is in force, called 2025-11-10 09:30 UTC: the market fell 5%"
    with pytest.raises(Stopped, match=f"{words}; called 2025-11-10 10:30 UTC: his word") as refusal:
        _send(tmp_path, broker, "o-2", SIX[1])
    assert refusal.value.blocker is Blocker.HALT and broker.submitted() == ("o-1",)
    sold = book.send(tmp_path, broker, Sale("s-1", A, 10), ROOM)
    assert sold == book.Sent("s-1", 10, None), "a sale stopped by a halt"
    for called in halt.in_force(tmp_path):
        halt.lift(tmp_path, called, at + timedelta(hours=1), "calm again")
    assert _send(tmp_path, broker, "o-2", SIX[1]).filled == 10, "lifted, and still nothing bought"
    door = Account(broker)  #: called while the broker is answering the send path
    door.between.append(lambda: halt.call(tmp_path, at + timedelta(hours=1), "as it answered"))
    with pytest.raises(Stopped, match="o-3: .*as it answered"):
        _send(tmp_path, door, "o-3", SIX[2])
    assert broker.submitted() == ("o-1", "s-1", "o-2"), "bought after the halt was called"
    broker.inject("E", 7)  #: each refusal names its blocker: the book, then the switch over both
    book.turn(tmp_path / "calm", book.Switch.ON, at, "his word")
    for desk, blocker in ((tmp_path / "calm", Blocker.KILL), (tmp_path / "new", Blocker.BOOK)):
        with pytest.raises(Stopped) as refusal:
            _send(desk, broker, "o-4", Line("E", "LSE", "GBP", 1))
        assert refusal.value.blocker is blocker
    with pytest.raises(Stopped, match="long only") as refusal:  #: and the gate
        book.send(tmp_path / "bare", Pretend(WEEK, {}), Sale("s-9", A, 10), ROOM)
    assert refusal.value.blocker is Blocker.GATE
    for answer in ((0, "refused", None), (10, None, Blocker.GATE)):
        with pytest.raises(ValueError, match="o-5"):  #: a reason and no blocker, or the reverse
            book.Sent("o-5", *answer)
    (tmp_path / halt.HALTS).write_text("", "utf-8")
    with pytest.raises(ValueError, match="halt"):  #: unreadable never reads as no halt
        _send(tmp_path, broker, "o-6", SIX[4])


class Account:
    """Any broker, not the pretend one by name: its rows as a real account's door gives them,
    and each reading of them counted."""

    def __init__(self, inner: Pretend) -> None:
        self.report, self.place, self.fills = inner.report, inner.place, inner.fills
        self.cancel = inner.cancel
        self.inner, self.read, self.between = inner, 0, list[Callable[[], object]]()
        self.rows, self.resting = (list[tuple[str, Decimal | int]]() for _ in range(2))

    def holdings(self) -> Iterable[tuple[str, Decimal | int]]:
        self.read += 1
        return self._then(self.rows or self.inner.holdings())

    def stops(self) -> Iterable[tuple[str, Decimal | int]]:
        return self._then(self.resting or self.inner.stops())

    def _then(
        self, answer: Iterable[tuple[str, Decimal | int]]
    ) -> Iterable[tuple[str, Decimal | int]]:
        """Give the answer; whatever waits between two readings happens after the first."""
        while self.between:
            self.between.pop()()
        return answer


def test_any_broker_stands_behind_the_send_path_its_rows_read_once_and_never_added(
    tmp_path: Path,
) -> None:
    pretend = Pretend(WEEK, {})
    pretend.open(MON)
    door = Account(pretend)
    assert _send(tmp_path, door).filled == 10 and door.read == 1, "one order, two readings"
    for second in (Decimal(4), 10):  #: two entries are never added up to the book's ten,
        door.rows = [("A", 6), ("A", second)]  #: nor is the first dropped for the second
        assert book.reconcile(tmp_path, door) == ("A",)
    with pytest.raises(Refused, match="s-1"):
        book.send(tmp_path, door, Sale("s-1", A, 10), ROOM)
    door.rows = [("A", 10), ("A CFD", 3)]  #: another product under A's name is not the line
    with pytest.raises(Refused, match=r"o-2: .*\['A CFD'\]"):
        _send(tmp_path, door, "o-2", Line("A CFD", "LSE", "GBP", 1))
    assert book.send(tmp_path, door, Sale("s-2", A, 10), ROOM).filled == 10, "A's shares agree"
    assert door.read == 6, "the broker's holdings read more than once for an order"
    door.rows = []
    assert _send(tmp_path, door, "o-3").filled == 10
    for second in (Decimal(4), 10):  #: nor are two stops added up, or one dropped
        door.resting = [("A", 6), ("A", second)]
        assert book.reconcile(tmp_path, door) == ("A",)
    door.resting = []
    door.between.append(lambda: pretend.open(TUE))  #: A's stop sells while the broker is read
    with pytest.raises(Refused, match=r"s-3: .*\['A'\]"):  #: or its sale would sell A short
        book.send(tmp_path, door, Sale("s-3", A, 10), ROOM)


def test_the_one_send_buys_a_sixth_line_on_paper_and_refuses_it_at_any_other_broker(
    tmp_path: Path,
) -> None:
    whole = Settings(Decimal(10_000), new_lines=9, open_risk=Decimal(1), correlation=Decimal(2))
    pretend = Pretend(WEEK, {})
    pretend.open(MON)
    real = Account(pretend)
    book.record_rates(tmp_path, MON, {"GBP": Decimal(1)})

    def buy(n: int, at: Any, room: Settings) -> int:
        order = Order(f"o-{n}", SIX[n], 10, Decimal(50), Decimal(1), Decimal(45))
        return book.send(tmp_path, at, order, room).filled

    assert [buy(n, real, whole) for n in range(3)] == [10] * 3
    with pytest.raises(Stopped, match="3 holdings already, at most 3"):  #: a tighter room stays
        buy(3, real, replace(whole, lines=3))
    assert [buy(n, real, whole) for n in (3, 4)] == [10] * 2
    with pytest.raises(Stopped, match="5 holdings already, at most 5"):
        buy(5, real, whole)
    assert buy(5, pretend, whole) == 10, "paper's sixth line refused"
    account = placing.Paper({}, tmp_path, lambda: datetime.now(UTC), paper.Door(paper.DESK))
    assert book._lines_held(account, whole) == whole, "the paper account held to real money's five"


@pytest.mark.parametrize(
    ("held", "entries", "named"),
    [
        ({"A": 25}, [("A", Decimal(25)), ("B", 0), ("B", 0)], []),  #: listed at no shares: not held
        ({}, [("A", 25)], [("A", 25, 0)]),
        ({"A": 25}, [], [("A", 0, 25)]),
        ({"A": 25}, [("A", 0)], [("A", 0, 25)]),
        ({"A": 25, "B": 4}, [("B", 5), ("A", -25)], [("A", -25, 25), ("B", 5, 4)]),
        ({}, [("A", Decimal("0.5"))], [("A", Decimal("0.5"), 0)]),
        #: entries that only add up to the book are two places, or a change while it was read
        ({"A": 25}, [("A", 20), ("A", 5)], [("A", 5, 25), ("A", 20, 25)]),
        ({"A": 25}, [("A", 25), ("A", 0)], [("A", 0, 25)]),
        ({}, [("A", 25), ("A", 0), ("A", -25)], [("A", -25, 0), ("A", 25, 0)]),
        ({"A": 25}, [("A", 25), ("A", 25)], [("A", 25, 25)] * 2),  #: fifty, in two places
        ({"A": 25}, [("A", 25), ("A", 5)], [("A", 5, 25), ("A", 25, 25)]),
    ],
)
def test_every_entry_of_the_brokers_is_the_books_own_shares_or_it_is_named(
    held: dict[str, int],
    entries: list[tuple[str, Decimal | int]],
    named: list[tuple[str, Decimal | int, int]],
) -> None:
    assert book.differences(held, iter(entries)) == tuple(book.Difference(*n) for n in named)


def test_the_round_trips_and_interest_carried_on_each_day_are_those_summed_afresh(
    tmp_path: Path,
) -> None:
    """THE SUMS CARRIED ON (book_fills._summed): asked each day, as SimCity asks, the round trips
    and the interest taken on from the day before are those summed from nothing, to the last digit,
    through a fill learned late, dated days back, and a fill corrected in place."""
    days = [MON + timedelta(days=n) for n in range(40) if (MON + timedelta(days=n)).weekday() < 5]
    fill = partial(Fill, symbol="A", price=Decimal(50))
    Sums = list[tuple[Decimal, tuple[book.RoundTrip, ...]]]
    first, carried, afresh = days[0], Sums(), Sums()
    for n, on in enumerate(days):
        book.record_rates(tmp_path, on, {"GBP": Decimal(1)})
        made = [fill(f"x-{n}.01", f"b-{n}", quantity=10, day=on)]
        made += [fill(f"y-{n}.01", f"b-{n - 1}", quantity=-10, day=on)] if n % 2 else []
        made += [fill(f"z-{n}.01", f"b-{n}", quantity=1, day=days[n - 3])] if n % 7 == 6 else []
        made += (
            [fill(f"x-{n - 1}.02", f"b-{n - 1}", quantity=10, day=days[n - 1])] if n == 9 else []
        )
        book._record(tmp_path, made)
        for sums in (carried, afresh):
            if sums is afresh:
                book_fills._SUMS.clear()
            asked = book.interest(tmp_path, SIX, Decimal(90_000), Decimal("0.04"), first, on)
            sums.append((asked, book.round_trips(tmp_path, SIX)))
    assert carried == afresh and carried[-1][1], "a sum carried on is not the sum afresh"
    assert len({str(asked) for asked, _ in carried}) == len(days), "the interest stood still"


def test_a_round_trip_pairs_each_sale_with_the_buys_it_closes_in_pounds_after_every_cost(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dollar, share = Line("U", "US", "USD", 1), replace(A, uk_tax=STAMP_DUTY)
    broker = Pretend({**WEEK, dollar: WEEK[SIX[1]]}, {})
    for on, rate in ((MON, "0.8"), (TUE, "0.75")):
        broker.open(on)
        book.record_rates(tmp_path, on, {"GBP": Decimal(1), "USD": Decimal(rate)})
        if on == MON:
            _send(tmp_path, broker)
            book.send(
                tmp_path, broker, Order("o-2", dollar, 10, *map(Decimal, (50, 0.8, 45))), ROOM
            )
            book.send(tmp_path, broker, Sale("s-1", A, 4), ROOM)
    book.send(tmp_path, broker, Sale("s-2", dollar, 10), ROOM)  #: after A's stop sold the rest
    trips = book.round_trips(tmp_path, (share, dollar))
    assert [(t.sell.order_id, t.buy.quantity, t.sell.quantity) for t in trips] == [
        ("s-1", 4, -4),
        ("o-1-stop", 6, -6),
        ("s-2", 10, -10),
    ]
    assert {t.buy.execution_id for t in trips[:2]} == {broker.fills()[0].execution_id}

    #: each leg's costs shared by its shares: a London order's fee at the desk's schedule (read,
    #: never copied), 0.11% of each leg to the spread and to slippage (a UK share's rate), three
    #: times that as the stop sells at 45, and the buy's tax
    def fee(leg: orders.Leg, shares: int, price: int) -> Decimal:
        return orders.charges(share, leg, shares, Decimal(price), Decimal(1)).commission

    bought = fee(orders.Leg.BUY, 10, 50)
    sold, stopped = fee(orders.Leg.SALE, 4, 50), fee(orders.Leg.STOP, 6, 45)
    assert [(t.gross, t.costs) for t in trips[:2]] == [
        (Decimal(0), Charges(bought * 4 / 10 + sold, *map(Decimal, ("0.44", "0.44", "0", "1")))),
        (
            Decimal(-30),
            Charges(bought * 6 / 10 + stopped, *map(Decimal, ("0.627", "1.221", "0", "1.5"))),
        ),
    ]
    #: the 10 dollar shares bought at 50 and 0.8 sold at 50 and 0.75: 25 pounds lost to the currency
    assert book.currency_gain((share, dollar), trips, book.pounds_per(tmp_path)) == Decimal(-25)
    #: the rates are read once for all the trips, never once a trip: SimCity asks every day,
    #: and its deep run hung two hours on one read per trip (22 Nov 19:29, book.py:406); counted
    #: where they are read, the file opened, the rates written whole just before by another hand
    #: (a day's own rates are added to the reading, never read again: book_parts.add), so one
    #: read is owed
    path = tmp_path / book_parts.RATES
    book_parts.keep(path, [*csv.reader(path.read_text(encoding="utf-8").splitlines())])
    was: Callable[..., IO[Any]] = Path.open
    rates_read = list[Path]()

    def counted_rates(path: Path, *args: Any, **kwargs: Any) -> IO[Any]:
        rates_read.extend([path] if path.name == book_parts.RATES else [])
        return was(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", counted_rates)
    pounds = book.pounds_per(tmp_path)
    assert book.currency_gain((share, dollar), trips * 20, pounds) == Decimal(-500)
    assert (
        book.open_currency_gain(
            tmp_path, (share, dollar), dict.fromkeys("AU", Decimal(50)), MON, pounds
        )
        == 0
    )
    assert len(rates_read) == 1, f"{len(rates_read)} reads of the rates, not one for the trips"
    #: BIC-03: before any fill the whole 3650 pounds is idle, a tenth a year is a pound a day
    early = trips[0].buy.day - timedelta(days=2)
    assert (
        book.interest(tmp_path, (share, dollar), Decimal(3650), Decimal("0.1"), early, early) == 1
    )
    #: over forty days it is those days asked one by one, and the ledger is read no more often
    #: for them than for one day: SimCity asks it every day, from the first fill on (#1628)
    span, read, fills = [early + timedelta(days=n) for n in range(40)], [], book.fills

    def counted(root: Path) -> tuple[Fill, ...]:
        read.append(1)
        return fills(root)

    monkeypatch.setattr(book_fills, "fills", counted)
    one = [
        book.interest(tmp_path, (share, dollar), Decimal(3650), Decimal("0.1"), d, d) for d in span
    ]
    each, read[:] = len(read) // len(span), []
    whole = book.interest(tmp_path, (share, dollar), Decimal(3650), Decimal("0.1"), *span[::39])
    assert whole == sum(one, Decimal(0)) and len(read) <= each, f"{len(read)} reads, not {each}"
    #: 500 dollars at 0.8, back at 0.75: a dollar's commission each way and the regulators'
    #: 1.225 cents on the sale; 0.03% conversion on the dollars moved each way
    conversion = Decimal("0.0003") * (501 * Decimal("0.8") + Decimal("498.98775") * Decimal("0.75"))
    assert trips[2].gross == -25 and trips[2].costs == Charges(
        Decimal("1.5591875"), Decimal("0.65875"), Decimal("0.65875"), conversion, Decimal(0)
    )
    #: each trip's profit is its gross less every line of the costs pinned above
    assert [t.profit for t in trips] == [t.gross - t.costs.total for t in trips], "every line off"
    #: a record's dealing is the money and costs of the fills no record before it counted, each
    #: at its own day's rate: Monday's three, then Tuesday's two; here, every trip's
    (out, mon), (back, tue) = (
        book.dealt(tmp_path, (share, dollar), *to) for to in ((MON, date.min, 0), (TUE, MON, 3))
    )
    assert out == -700 and back == 645
    assert mon + tue == trips[0].costs + trips[1].costs + trips[2].costs
    #: s-1's 200 pounds, had it reached the ledger after Monday's record, are Tuesday's
    assert book.dealt(tmp_path, (share, dollar), TUE, MON, 2)[0] == back + 200
    with pytest.raises(ValueError, match="holds 3"):  #: a ledger that has lost a fill
        book.dealt(tmp_path, (share, dollar), TUE, MON, 4)
    assert book.positions(tmp_path, MON) == {"A": 6, "U": 10} and book.positions(tmp_path) == {}
    assert [str(book.rate(tmp_path, "USD", on)) for on in (MON, TUE)] == ["0.8", "0.75"]
    with pytest.raises(ValueError, match="USD"):  #: a day's rate is its own, never an older day's
        book.rate(tmp_path, "USD", date(2025, 11, 14))
    with pytest.raises(ValueError, match="U"):
        book.round_trips(tmp_path, (A,))
    with pytest.raises(ValueError, match="kept at 0.75"):  #: a day's fills are never repriced
        book.record_rates(tmp_path, TUE, {"USD": Decimal("0.76")})
    for wrong in ({"GBP": Decimal("0.9")}, {"USD": Decimal(0)}):
        with pytest.raises(ValueError, match="a rate of"):
            book.record_rates(tmp_path, date(2025, 11, 12), wrong)
    told = book.attributed(trips, lambda t: t.buy.symbol)
    assert sum(told.values(), Decimal(0)) == sum(t.profit for t in trips) and set(told) == {
        "A",
        "U",
    }


def test_a_trade_is_told_with_its_strategy_and_the_bar_its_signal_read(tmp_path: Path) -> None:
    broker = Pretend(WEEK, {})
    broker.open(MON)
    book.record_rates(tmp_path, MON, {"GBP": Decimal(1)})
    _send(tmp_path, broker, "20251107-rsi-A")
    book.send(tmp_path, broker, Sale("20251107-rsi-A-s", A, 10), ROOM)
    trips, friday = book.round_trips(tmp_path, (A,)), _bar(date(2025, 11, 7), 48)
    (story,) = book.told(trips, {A: (friday, *WEEK[A])})
    assert (story.strategy, story.held, story.bar) == ("rsi", 0, friday)
    with pytest.raises(ValueError, match="no bar before"):
        book.told(trips, {A: WEEK[A]})


def test_a_fill_the_broker_reports_and_the_send_path_never_recorded_is_booked_by_the_next_reconcile(
    tmp_path: Path,
) -> None:
    """R-RUNNER-533 (SMGB, 25 Nov): the desk's and the zoo's orders filled at the broker, no fill
    reached the ledger, and every later send refused 'the book is not the broker's'."""
    broker = Pretend(WEEK, {})
    broker.open(MON)
    for name in ("o-1", "zoo-bollinger-2"):  #: placed at the broker, the send path never saw them
        broker.place(Order(name, A, 5, *map(Decimal, (50, 1, 45))))
    assert book.positions(tmp_path) == {}, "nothing booked before the reconcile"
    assert book.reconcile(tmp_path, broker) == (), "the book is the broker's once it has collected"
    assert book.positions(tmp_path) == {"A": 10} and book.fills(tmp_path) == broker.fills()
    order, room = Order("o-3", A, 1, *map(Decimal, (50, 1, 45))), Settings(Decimal(20_000))
    assert book.send(tmp_path, broker, order, room).filled == 1, "the next send is not refused"
    #: 505 pounds at risk (no stop kept for 10 of A: all 500 at risk) is within 3% of 20,000


def test_a_line_the_desk_and_the_zoo_both_hold_each_under_its_own_stop_reconciles(
    tmp_path: Path,
) -> None:
    """7 Dec (O366): book and broker both held 25 VHYG, the desk's stop 24 and the zoo's 1, yet
    the book was 'not the broker's' on VHYG and the day published no profit."""
    vhyg = Line("VHYG", "LSE", "GBP", 1)
    broker = Pretend({vhyg: (_bar(MON, 49),)}, {})
    broker.open(MON)
    for name, n in (("20251110-s-VHYG", 24), ("20251110-zoo_x-VHYG", 1)):
        broker.place(Order(name, vhyg, n, *map(Decimal, (50, 1, 45))))
    assert [dict(side) for side in broker.sides()] == [{"VHYG": 24}, {"VHYG": 1}], "two sides"
    assert book.reconcile(tmp_path, broker) == ()


def test_a_fill_on_a_day_with_no_rate_is_owed_never_stops_the_book(tmp_path: Path) -> None:
    """7 Dec, SimCity world 35: a fill booked on a day with no kept rate refused every later day."""
    broker = Pretend(WEEK, {})
    broker.open(MON)
    book.record_rates(tmp_path, MON, {"GBP": Decimal(1)})
    _send(tmp_path, broker, "o-1", n=4)
    broker.place(Order("o-2", A, 6, *map(Decimal, (50, 1, 45))))  #: booked by reconcile, no rate
    book.reconcile(tmp_path, broker)
    assert len(book.fills(tmp_path)) == 2 and book._rate_owed(tmp_path, SIX) == ()
    broker.open(TUE)  #: TUE's stop fill lands on a day with no rate kept
    book.reconcile(tmp_path, broker)
    stop = book.fills(tmp_path)[-1]
    assert stop.day == TUE and book._rate_owed(tmp_path, SIX) == (stop.execution_id,)
    moved, costs = book.dealt(tmp_path, SIX, TUE, MON, 0)
    assert moved == -10 * 50 and costs.total > 0, "the counted fills' money; the owed one apart"
    assert book.round_trips(tmp_path, SIX) == ()
    owed = book.interest(tmp_path, SIX, Decimal(1000), Decimal("0.01"), MON, TUE)
    book.record_rates(tmp_path, TUE, {"GBP": Decimal(1)})  #: kept later, priced in this process
    assert book._rate_owed(tmp_path, SIX) == ()
    trips = book.round_trips(tmp_path, SIX)
    assert len(trips) == 2 and {t.sell.execution_id for t in trips} == {stop.execution_id}
    assert book.interest(tmp_path, SIX, Decimal(1000), Decimal("0.01"), MON, TUE) != owed


def _ends_alone(tmp_path: Path, broker: Pretend, filled: int) -> None:
    """A 2110 ends o-1's send alone, `filled` shares counted, no note left; o-2 then fills."""
    broker.open(MON)
    sent = _send(tmp_path, broker)
    assert (sent.order_id, sent.filled, sent.blocker) == ("o-1", filled, Blocker.BROKER)
    assert "2110" in str(sent.reason) and not (tmp_path / book.GOING).exists()
    assert (broker.submitted() == ()) is (filled == 0)
    assert _send(tmp_path, broker, "o-2").filled == 10


class _Blipping(Pretend):
    def report(self, order_id: str) -> Any:
        """The gateway's 2110 while the desk asks after o-1."""
        if order_id == "o-1":
            raise Disconnected("the gateway says 2110")
        return super().report(order_id)


def test_a_link_lost_while_asking_an_orders_report_ends_that_send_and_the_next_order_goes(
    tmp_path: Path,
) -> None:
    _ends_alone(tmp_path, _Blipping(WEEK, {}), 0)


class _BlippingHoldings(Pretend):
    blip = True

    def holdings(self) -> Any:
        """The gateway's 2110 on the first read of the account, before o-1 is placed."""
        if self.blip:
            self.blip = False
            raise Disconnected("the gateway says 2110")
        return super().holdings()


def test_a_link_lost_while_reading_the_account_before_the_place_ends_that_send_and_the_next_order_goes(  # noqa: E501 - the box's named check
    tmp_path: Path,
) -> None:
    _ends_alone(tmp_path, _BlippingHoldings(WEEK, {}), 0)


class _BlippingFills(Pretend):
    blip = True

    def fills(self) -> tuple[Fill, ...]:
        """The gateway's 2110 on the first read of the fills after o-1 is placed."""
        if self.blip and self.submitted():
            self.blip = False
            raise Disconnected("the gateway says 2110")
        return super().fills()


def test_a_link_lost_reading_the_fills_after_the_place_ends_that_send_its_fill_counted_and_the_next_order_goes(  # noqa: E501 - the box's named check
    tmp_path: Path,
) -> None:
    _ends_alone(tmp_path, _BlippingFills(WEEK, {}), 10)
    assert book.summed(tmp_path) == {"A": 20}


class _Gapping(Pretend):
    def fills(self) -> tuple[Fill, ...]:
        """The broker's fills, and a stop that sold the buy's shares far under its price."""
        told = super().fills()
        return (*told, Fill("9.9.01", "o-1-stop", "A", -3, Decimal(20), TUE)) if told else told


def test_a_stop_that_sells_on_its_buys_day_past_the_gap_loss_halts_buying_from_the_send(
    tmp_path: Path,
) -> None:
    broker = _Gapping(WEEK, {})
    broker.open(TUE)
    book.record_rates(tmp_path, TUE, {"GBP": Decimal(1)})
    order = Order("o-1", A, 3, *map(Decimal, (50, 1, 45)))  #: limit 5% of 1,000 = 50; lost 90
    book.send(tmp_path, broker, order, Settings(Decimal(1000)), lambda *_: None)
    assert halt.in_force(tmp_path), "the gap sold at the send stands the desk down"


def test_a_gap_whose_rate_is_missing_is_refused_before_the_ledger_is_written_and_judged_on_the_next(
    tmp_path: Path,
) -> None:
    broker = _Gapping(WEEK, {})
    broker.open(TUE)
    order = Order("o-1", A, 3, *map(Decimal, (50, 1, 45)))
    with pytest.raises(ValueError, match="no GBP rate"):
        book.send(tmp_path, broker, order, Settings(Decimal(1000)))
    assert book.fills(tmp_path) == (), "a sale recorded unjudged is never judged"
    book.record_rates(tmp_path, TUE, {"GBP": Decimal(1)})
    book.send(tmp_path, broker, order, Settings(Decimal(1000)))
    assert halt.in_force(tmp_path)


def test_a_holding_another_book_owns_beside_the_desk_is_not_a_difference(tmp_path: Path) -> None:
    broker = Pretend(WEEK, {})
    broker.open(MON)
    _send(tmp_path, broker, "o-0", SIX[0])
    broker.inject("E", 7)  #: conformance's own, kept in its book beside the desk's
    broker.inject("F", 2)  #: nobody's book
    assert book.reckon(tmp_path, broker)[1] == ("E", "F")
    assert book.reckon(tmp_path, broker, None, {"E": 7})[1] == ("F",), "only the stranger"


def test_the_books_fills_live_in_their_own_module() -> None:
    """THE BOOK SPLIT (money-split-day-book): whose each fill is, the shares held, a day's dealing,
    the round trips, their stories and the interest are made in desk.book_fills alone, and the
    book gives its callers the very same ones, so the send path's file has room to grow."""
    sums: tuple[Any, ...] = (book.Side, book.side, book.holders, book.positions, book.dealt)
    sums += (book.RoundTrip, book.round_trips, book.told, book.interest, book._rate_owed)
    assert {made.__module__ for made in sums} == {"desk.book_fills"}
    assert all(getattr(book_fills, made.__name__) is made for made in sums)


def test_one_home_says_how_far_each_broker_fault_reaches() -> None:
    from desk import placing

    for fault, far in (
        (Refused("no"), book.Reach.ORDER),
        (Disconnected("dropped"), book.Reach.ORDER),
        (placing.Unprotected("stop ended"), book.Reach.LINE),
        (placing.NotCancelled("still working"), book.Reach.DESK),
        (Crash("died"), book.Reach.DESK),
    ):
        assert book.reach(fault, sent=False) is far
    assert book.reach(RuntimeError("fate unknown"), sent=True) is book.Reach.DESK
    with pytest.raises(TypeError, match="no known reach"):
        book.reach(RuntimeError("unmet"), sent=False)


def test_the_eleventh_order_inside_a_minute_is_refused_by_the_one_send_with_the_moment_it_may_go(
    tmp_path: Path,
) -> None:
    line, mon = Line("A", "LSE", "GBP", 1), date(2025, 11, 10)
    bar = Bar(mon, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1)
    broker = Pretend({line: (bar,)}, {})
    broker.open(mon)
    room = Settings(Decimal(10_000))
    now = datetime(2025, 11, 10, 8, 5, tzinfo=UTC)
    ten = tuple(now - timedelta(seconds=s) for s in range(1, 11))
    order = Order("o-1", line, 10, *map(Decimal, (50, 1, 45)))
    held = book.send(tmp_path, broker, order, room, sent=ten, now=now)
    assert held.filled == 0 and held.blocker is Blocker.GATE, held
    assert "10 orders in a minute" in (held.reason or ""), held.reason
    assert "08:05:50" in (held.reason or ""), held.reason
    assert not book.fills(tmp_path), "a held order wrote a fill"
    assert book.send(tmp_path, broker, order, room, sent=ten[:9], now=now).filled == 10


def test_an_order_the_broker_already_filled_is_recorded_though_ten_went_in_the_minute(
    tmp_path: Path,
) -> None:
    line, mon = Line("A", "LSE", "GBP", 1), date(2025, 11, 10)
    bar = Bar(mon, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1)
    broker = Pretend({line: (bar,)}, {})
    broker.open(mon)
    room, now = Settings(Decimal(10_000)), datetime(2025, 11, 10, 8, 5, tzinfo=UTC)
    order = Order("o-1", line, 10, *map(Decimal, (50, 1, 45)))
    assert book.send(tmp_path, broker, order, room).filled == 10
    ten = tuple(now - timedelta(seconds=s) for s in range(1, 11))
    again = book.send(tmp_path, broker, order, room, sent=ten, now=now)
    assert again.blocker is not Blocker.GATE and again.filled == 10, again


def test_the_one_send_keeps_its_own_moments_and_holds_the_eleventh_order_inside_a_minute(
    tmp_path: Path,
) -> None:
    mon = date(2025, 11, 10)
    bar = Bar(mon, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1)
    lines = [Line(f"L{n}", "LSE", "GBP", 1) for n in range(5)]
    broker = Pretend({line: (bar,) for line in lines}, {})
    broker.open(mon)
    room, start = Settings(Decimal(100_000)), datetime(2025, 11, 10, 8, 5, tzinfo=UTC)
    orders: list[Order | Sale] = [
        Order(f"b-{n}", lines[n], 3, *map(Decimal, (50, 1, 45))) for n in range(5)
    ]
    orders += [Sale(f"s-{n}", lines[n], 1) for n in range(5)]
    for n, order in enumerate(orders):
        went = book.send(tmp_path, broker, order, room, now=start + timedelta(seconds=n))
        assert went.filled > 0, went
    at = start + timedelta(seconds=20)
    eleventh = book.send(tmp_path, broker, Sale("s-5", lines[0], 1), room, now=at)
    assert eleventh.filled == 0 and eleventh.blocker is Blocker.GATE, eleventh
    assert "10 orders in a minute" in (eleventh.reason or ""), eleventh.reason
    later = start + timedelta(seconds=75)
    assert book.send(tmp_path, broker, Sale("s-6", lines[1], 1), room, now=later).filled == 1
