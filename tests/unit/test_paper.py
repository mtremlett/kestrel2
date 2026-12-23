"""The paper broker's door: the account is read exactly as the gateway gives it, only a
paper account is read at all, and every difference from the desk's book is named."""

from __future__ import annotations

import io
import re
import socket
import struct
import time
from collections.abc import Callable, Sequence
from contextlib import nullcontext
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import BinaryIO

import pytest

from desk import paper
from desk.broker import Disconnected
from desk.lines import NO_TAX, Line
from desk.paper import (
    Account,
    Holding,
    Resting,
)

LINES = (Line("AAPL", "US", "USD", 1, NO_TAX), Line("SMGB", "LSE", "GBP", 1, NO_TAX))
#: Messages as the real gateway sent them on 13 November 2026, the account's code changed,
#: and AAPL's local name, so that a reader taking it for the symbol is caught.
HELLO = ("176", "20261113 17:42:38 Greenwich Mean Time")
ACCOUNTS, READY = ("15", "1", "DU0000001"), ("9", "1", "1")
FEED = ("4", "2", "-1", "2104", "Market data farm connection is OK:eufarm", "")
FLAT = "61 3 DU0000001 265598 AAPL STK  0.0   NASDAQ USD AAPL.O NMS 0 0.0".split(" ")
HELD = "61 3 DU0000001 458512497 SMGB STK  0.0   LSEETF GBP SMGB EUE2 25 31.5".split(" ")
#: An open order's head, its fields placed as in the real ones of 14 November 2026 (136 in all).
STOP = (
    "5 7 265598 AAPL STK  0 ?  SMART USD AAPL.O NMS SELL 10 STP 0.0 171.5 GTC  DU0000001  0"
    " 20261112-rsi2-AAPL-stop 31 1234567 0 0 0".split(" ")
)
STATUS = ("3", "7", "PreSubmitted", "0", "10", "0", "1234567", "0", "0", "31", "", "0")
PART = ("3", "7", "Submitted", "4", "6", "171.4", "1234567", "0", "171.4", "31", "", "0")
ENDS = (("62", "1"), ("53", "1"))
SMGB = Holding("DU0000001", "SMGB", "STK", "GBP", Decimal(25))
LIVE = ("15", "1", "U7654321")
HEAD = ("1234567", "7", "31", "DU0000001", "AAPL", "SELL", Decimal(10), "STP", "265598")
AAPL_STOP = Resting(*HEAD, "20261112-rsi2-AAPL-stop", "PreSubmitted", Decimal(10), Decimal("171.5"))
GONE = ("4", "2", "7", "202", "Order Canceled - reason:", "")  # news of an order, no fault
NEXT = ("9", "1", "41")  # the gateway, ready: the number its next order goes under
Said = Sequence[Sequence[str]]  # what the gateway says in one conversation
TWO = "SMGB STK GBP: the broker holds {} in one of 2 entries, the desk's book {}"


def _wire(*messages: Sequence[str]) -> io.BytesIO:
    """What the gateway sends: each message's length, then its fields ended by a zero byte."""
    bodies = ("".join(f"{field}\0" for field in fields).encode() for fields in messages)
    return io.BytesIO(b"".join(struct.pack(">I", len(body)) + body for body in bodies))


def _but(fields: Sequence[str], at: int, value: str) -> list[str]:
    return [*fields[:at], value, *fields[at + 1 :]]


def _order(
    number: str, deal: str, ref: str, state: str, left: int = 26, client: str = "222"
) -> tuple[Sequence[str], Sequence[str]]:
    """An order open on IITU and the broker's last word of it: deal is its action, kind, level."""
    action, kind, *level = deal.split()
    said = (number, "212969319", action, kind, *(level or ["171.5"]), ref, client, client + number)
    order: dict[int, str] = dict(zip((1, 2, 13, 15, 17, 23, 24, 25), said, strict=True))
    status = ("3", number, state, "0", str(left), "0", client + number, "0", "0", client, "", "0")
    return [order.get(n, field) for n, field in enumerate(STOP)], status


def _account(holdings: Sequence[Sequence[str]], *orders: Sequence[str]) -> list[Sequence[str]]:
    return [*holdings, ENDS[0], *orders, ENDS[1]]


class _Silent(io.BytesIO):
    """A gateway that has said its last and does not hang up: the door's wait runs out."""

    def read(self, size: int | None = -1) -> bytes:
        if self.tell() == len(self.getvalue()):
            raise TimeoutError("timed out")
        return super().read(size)


WAITS = list[float]()  #: how long the desk waited at each conversation of the last _gateway


def _gateway(
    patch: pytest.MonkeyPatch, *answers: Sequence[Sequence[str]], silent: bool = False
) -> list[bytes]:
    """A gateway that answers each conversation the desk opens with the next of answers, and
    none after them; what the desk sent in each, after its greeting and its start. Its
    answer given, it hangs up; or, silent, says no more and does not."""
    left, sent = list(answers), list[bytes]()
    WAITS.clear()

    def dial(
        talk: Callable[[BinaryIO, paper.Send], object], seconds: float | None = None
    ) -> object:
        said: list[bytes] = []
        WAITS.append(paper.SECONDS if seconds is None else seconds)
        wire = _wire(HELLO, ACCOUNTS, NEXT, *left.pop(0))
        try:
            return talk(_Silent(wire.getvalue()) if silent else wire, said.append)
        finally:
            sent.append(b"".join(said[2:]))

    patch.setattr(paper, "dial", dial)
    return sent


def _smgb(*shares: int) -> Account:
    return Account(tuple(replace(SMGB, shares=Decimal(n)) for n in shares), ())


def _named(symbol: str) -> Account:
    return Account((replace(SMGB, symbol=symbol),), ())


def _read(*messages: Sequence[str]) -> tuple[Account, list[bytes]]:
    sent: list[bytes] = []
    return paper.converse(_wire(HELLO, *messages), sent.append), sent


def test_the_account_is_read_as_the_gateway_gives_it_and_nothing_else_is_sent() -> None:
    told = (ACCOUNTS, FEED, READY, FEED, GONE, FLAT, HELD, ENDS[0], STOP, STATUS, ENDS[1])
    # the real gateway opens by telling, unasked, each order of this client's still open
    account, sent = _read(STOP, STATUS, ENDS[1], *told)
    assert account == Account(
        (Holding("DU0000001", "AAPL", "STK", "USD", Decimal(0)), SMGB), (AAPL_STOP,)
    )
    assert sent == [
        b"API\x00\x00\x00\x00\x04v176",  # the one version offered
        b"\x00\x00\x00\x0a71\x002\x00222\x00\x00",  # start, as the desk's own client
        b"\x00\x00\x00\x0561\x001\x00\x00\x00\x00\x0516\x001\x00",  # positions; open orders
    ]
    # the lists end either way; an order is read from its head alone, under its own number
    # at its client, and stands where the broker last said, wherever its state comes. One told
    # again (the real gateway tells one again, unasked, as it settles it) is one order, by the
    # broker's own id for it, as last told: here its shares changed, which is not yet seen of it
    again = (STATUS, STOP, _but(_but(STOP[:26], 1, "9"), 14, "4"), PART)
    late, _ = _read(ACCOUNTS, READY, *again, ENDS[1], HELD, ENDS[0])
    part = replace(AAPL_STOP, number="9", shares=Decimal(4), state="Submitted", left=Decimal(6))
    assert late == Account((SMGB,), (part,))
    # only a stop has a level: what the broker writes in its place on another order is not read
    market, _ = _read(ACCOUNTS, READY, _but(_but(STOP, 15, "MKT"), 17, "1.79E308"), STATUS, *ENDS)
    assert market.orders == (replace(AAPL_STOP, kind="MKT", level=None),)


@pytest.mark.parametrize(
    ("messages", "error", "saying"),
    [
        ((LIVE, READY), paper.NotPaper, "U7654321"),
        ((READY, LIVE), paper.NotPaper, "U7654321"),
        ((("15", "1", "DU0000001,F7654321"), READY), paper.NotPaper, "F7654321"),
        ((("15", "1", "I7654321,DU0000001"), READY), paper.NotPaper, "I7654321"),
        ((("15", "1", ""), READY), paper.NotPaper, "''"),
        ((ACCOUNTS,), ConnectionError, "hung up"),
        # ready, but with no number the desk's next order could go under
        ((ACCOUNTS, ("9", "1")), ValueError, "next order"),
        ((ACCOUNTS, ("9", "1", "-4")), ValueError, "next order"),
        ((ACCOUNTS, ("9", "1", "41", "")), ValueError, "next order"),
    ],
)
def test_nothing_is_asked_until_the_gateway_is_ready_and_its_accounts_are_all_paper(
    messages: tuple[Sequence[str], ...], error: type[Exception], saying: str
) -> None:
    sent: list[bytes] = []
    with pytest.raises(error, match=saying):
        paper.converse(_wire(HELLO, *messages, *ENDS), sent.append)
    assert len(sent) == 2  # the greeting and the start: no question about the account
    # once ready, the start gives the number the gateway takes the desk's next order under
    assert paper.start(_wire(HELLO, ("9", "1", "7"), ("9", "1", "41"), ACCOUNTS), sent.append) == 41


@pytest.mark.parametrize(
    ("messages", "error", "saying"),
    [
        ((), ConnectionError, "hung up"),
        ((ACCOUNTS, READY, FLAT), ConnectionError, "hung up"),
        ((("4", "2", "-1", "326", "client id is already in use", ""),), ConnectionError, "326"),
        ((ACCOUNTS, READY, ("4", "2", "-1", "1100", "lost", "")), ConnectionError, "1100"),
        ((ACCOUNTS, READY, ("4", "2", "-1", "2157", "no look-up", "")), ConnectionError, "2157"),
        ((ACCOUNTS, ("99", "1")), ValueError, "99"),
        ((ACCOUNTS, ()), ValueError, "cut short"),
        ((("15", "1"),), ValueError, "cut short"),
        ((ACCOUNTS, ("4", "2", "-1", "2104")), ValueError, "cut short"),
        ((ACCOUNTS, READY, FLAT[:-1]), ValueError, "AAPL"),
        ((ACCOUNTS, READY, [*FLAT, ""]), ValueError, "AAPL"),
        # a kind or a currency of two words could make one name of two things
        ((ACCOUNTS, READY, [*FLAT[:5], "B STK", *FLAT[6:]]), ValueError, "B STK"),
        ((ACCOUNTS, READY, [*FLAT[:11], "STK USD", *FLAT[12:]]), ValueError, "STK USD"),
        ((ACCOUNTS, READY, [*FLAT[:5], "", *FLAT[6:]]), ValueError, "cannot trust"),
        ((ACCOUNTS, READY, [*FLAT[:11], "", *FLAT[12:]]), ValueError, "cannot trust"),
        ((ACCOUNTS, READY, [*FLAT[:14], "NaN", FLAT[15]]), ValueError, "NaN"),
        ((ACCOUNTS, READY, [*FLAT[:14], "Infinity", FLAT[15]]), ValueError, "Infinity"),
        ((ACCOUNTS, READY, STOP[:25], *ENDS), ValueError, "AAPL"),
        # listed as open is not being worked: an order with no state of its own is not read
        ((ACCOUNTS, READY, STOP, *ENDS), ValueError, "no state"),
        ((ACCOUNTS, READY, STOP, _but(STATUS, 6, "7"), *ENDS), ValueError, "1234567"),
        # orders are told apart by the broker's id: one under none could hide another
        ((ACCOUNTS, READY, _but(STOP, 25, "0"), _but(STATUS, 6, "0"), *ENDS), ValueError, "no id"),
        ((ACCOUNTS, READY, _but(STOP, 25, ""), _but(STATUS, 6, ""), *ENDS), ValueError, "no id"),
        ((ACCOUNTS, READY, STOP, STATUS[:-1]), ValueError, "shape"),
        ((ACCOUNTS, READY, STOP, [*STATUS, ""]), ValueError, "shape"),
        ((ACCOUNTS, READY, _but(STATUS, 4, "")), ValueError, "plain number"),
        ((ACCOUNTS, READY, _but(STOP, 14, "1E+1"), *ENDS), ValueError, "plain number"),
        ((ACCOUNTS, READY, _but(STOP, 17, "1.79E308"), STATUS, *ENDS), ValueError, "plain number"),
        ((ACCOUNTS, READY, [*FLAT[:14], "1_0", FLAT[15]]), ValueError, "plain number"),
        ((ACCOUNTS, READY, _but(STOP, 13, "SSHORT"), STATUS, *ENDS), ValueError, "SSHORT"),
        ((ACCOUNTS, READY, [*FLAT[:2], "U7654321", *FLAT[3:]]), paper.NotPaper, "U7654321"),
        ((ACCOUNTS, READY, _but(STOP, 20, "U7654321"), *ENDS), paper.NotPaper, "U7654321"),
    ],
)
def test_an_answer_the_desk_cannot_trust_stops_the_reading(
    messages: tuple[Sequence[str], ...], error: type[Exception], saying: str
) -> None:
    with pytest.raises(error, match=saying):
        _read(*messages)


@pytest.mark.parametrize("hello", [("178", HELLO[1]), ("176",), FEED])
def test_any_greeting_but_the_one_version_is_refused(hello: tuple[str, ...]) -> None:
    with pytest.raises(ValueError, match="176 only"):
        paper.converse(_wire(hello, ACCOUNTS, READY, *ENDS), lambda _: None)


@pytest.mark.parametrize("code", ["1100", "2110", "2157"])
def test_the_gateways_1101_and_1102_are_link_news_never_a_kill(code: str) -> None:
    with pytest.raises(Disconnected, match=code):
        _read(ACCOUNTS, READY, ("4", "2", "-1", code, "link", ""))


def test_half_a_message_is_a_gateway_that_hung_up() -> None:
    with pytest.raises(ConnectionError, match="hung up"):
        paper.converse(io.BytesIO(_wire(HELLO, ACCOUNTS).getvalue()[:-3]), lambda _: None)


def test_the_door_dials_the_paper_port_on_this_machine_and_no_other(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dialled: list[object] = []
    sent: list[bytes] = []
    answer = _wire(HELLO, ACCOUNTS, READY, HELD, *ENDS)
    link = SimpleNamespace(
        sendall=sent.append,
        shutdown=lambda _how: None,
        settimeout=int,
        recv=answer.read,
    )

    def dial(address: tuple[str, int], timeout: float) -> nullcontext[SimpleNamespace]:
        dialled.extend((address, timeout))
        return nullcontext(link)

    monkeypatch.setattr(socket, "create_connection", dial)
    assert paper.read(paper.Door(paper.DESK)) == Account((SMGB,), ())
    assert dialled == [("127.0.0.1", 4002), paper.SECONDS] and len(sent) == 3


def test_a_book_that_is_the_brokers_has_no_difference() -> None:
    flat = Holding("DU0000001", "AAPL", "STK", "USD", Decimal(0))
    assert paper.differences(Account((SMGB, flat), ()), {"SMGB": 25}, LINES) == ()


@pytest.mark.parametrize(
    ("account", "held", "named"),
    [
        (_smgb(25), {}, "SMGB STK GBP: the broker holds 25, the desk's book 0"),
        (_smgb(), {"SMGB": 25}, "SMGB STK GBP: the broker holds 0, the desk's book 25"),
        (_smgb(25), {"SMGB": 24}, "SMGB STK GBP: the broker holds 25, the desk's book 24"),
        (_smgb(-25), {"SMGB": 25}, "SMGB STK GBP: the broker holds -25, the desk's book 25"),
        # a line in two entries is never the book's one line: two places, or a change mid-reading
        (_smgb(20, 5), {"SMGB": 25}, TWO.format(5, 25)),
        (_smgb(25, 0), {"SMGB": 25}, TWO.format(0, 25)),
        (_smgb(25, -25), {}, TWO.format(-25, 0)),
        (_smgb(25, 5), {"SMGB": 25}, TWO.format(25, 25)),  # the entry that matches is named too
        (_smgb(25, 25), {"SMGB": 25}, TWO.format(25, 25)),  # each the book's shares: twice the book
        (
            _smgb(0, 0, 25),
            {},
            "SMGB STK GBP: the broker holds 25 in one of 3 entries, the desk's book 0",
        ),
        (Account((), ()), {"AAPL": 3}, "AAPL STK USD: the broker holds 0, the desk's book 3"),
        # a holding that is no line of the desk's, and a name taken exactly as the broker gives it
        (_named("TSLA"), {}, "TSLA STK GBP: the broker holds 25, the desk's book 0"),
        (_named("smgb "), {"SMGB": 25}, "smgb  STK GBP: the broker holds 25, the desk's book 0"),
        (
            Account((replace(SMGB, currency="EUR"),), ()),
            {"SMGB": 25},
            "SMGB STK EUR: the broker holds 25, the desk's book 0",
        ),
        (
            Account((replace(SMGB, kind="CFD", shares=Decimal("0.5")),), ()),
            {},
            "SMGB CFD GBP: the broker holds 0.5, the desk's book 0",
        ),
    ],
)
def test_every_difference_from_the_book_is_named(
    account: Account, held: dict[str, int], named: str
) -> None:
    assert named in paper.differences(account, held, LINES)


def test_each_entry_is_named_once_in_order_by_its_own_name_and_no_order_is() -> None:
    flat = Holding("DU0000001", "AAPL", "STK", "USD", Decimal(0))
    other = replace(SMGB, account="DU0000002")  # a second paper account holding the same
    account = Account((SMGB, flat, replace(SMGB, currency="EUR"), other), (AAPL_STOP,))
    assert paper.differences(account, {"SMGB": 25}, LINES) == (
        "SMGB STK EUR: the broker holds 25, the desk's book 0",  # one entry under its name
        TWO.format(25, 25),
        TWO.format(25, 25),  # each entry named, though the two read alike
    )  # the orders resting there are the day's check's to tell apart (test_clearance.py)


def test_a_held_line_the_desk_was_not_given_is_always_named_and_never_read_as_none() -> None:
    """Its holding cannot be matched with no currency to know it by: named though the shares read
    the same, with the broker's entries as given, and every other line is still compared."""
    held, say = {"XXXX": 25, "SMGB": 25}, "XXXX: the desk's book holds 25 and the desk was given no"
    for entries, told in (
        ((), "under the name: none"),
        ((replace(SMGB, symbol="XXXX"),), "under the name: XXXX STK GBP 25"),
    ):
        (named,) = paper.differences(Account((SMGB, *entries), ()), held, LINES)
        assert named.startswith(say) and named.endswith(told)
        assert len(paper.differences(Account(entries, ()), held, LINES)) == 2


def test_a_process_apart_from_the_desk_reads_the_account_less_the_desks_holdings_and_orders(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    desks, mine = (replace(AAPL_STOP, client=str(paper.DESK + n)) for n in (0, 1))
    zoos = replace(AAPL_STOP, client=str(paper.ZOO_CLIENT))  # the zoo's stop: the desk's side too
    account = Account((SMGB, replace(SMGB, symbol="XYZ")), (desks, mine, zoos))
    monkeypatch.setattr(paper, "dial", lambda _talk: account)
    assert paper.read(paper.Door(paper.DESK)) == account  # every other door sees the whole
    apart = paper.Door(paper.DESK + 1, paper.Apart(frozenset({SMGB.name})))
    assert paper.read(apart) == Account((replace(SMGB, symbol="XYZ"),), (mine,))  # 7 Dec, VHYG
    assert paper.whole(apart) == account


def test_two_stops_on_one_ticker_rest_apart_by_side() -> None:
    desk, zoo = (
        _order("7", "SELL STP", "desk-stop", "PreSubmitted", 10),
        _order("8", "SELL STP", "zoo-stop", "PreSubmitted", 10, str(paper.ZOO_CLIENT)),
    )
    both, _ = _read(ACCOUNTS, READY, *_account([FLAT], desk[0], desk[1], zoo[0], zoo[1]))
    assert [o.ref for o in stops_of(both, "AAPL", paper.DESK)] == ["desk-stop"]
    assert [o.ref for o in stops_of(both, "AAPL", paper.ZOO_CLIENT)] == ["zoo-stop"]
    after, _ = _read(ACCOUNTS, READY, *_account([FLAT], desk[0], desk[1]))
    assert [o.ref for o in stops_of(after, "AAPL", paper.DESK)] == ["desk-stop"]
    assert stops_of(both, "SMGB", paper.DESK) == ()


def test_the_shares_a_sides_stop_is_for_have_one_home_used_by_the_restop_and_the_restart() -> None:
    held = frozenset({"PreSubmitted", "Submitted"})
    zoo = str(paper.ZOO_CLIENT)

    def account(shares: int) -> Account:
        return Account((), (replace(AAPL_STOP, client=zoo, left=Decimal(shares)),))

    assert paper.uncovered(account(4), "265598", Decimal(10), paper.ZOO_CLIENT, held) == 6
    assert paper.uncovered(account(12), "265598", Decimal(10), paper.ZOO_CLIENT, held) == 0
    placing_src, running_src = (
        Path(f"desk/{n}.py").read_text(encoding="utf-8") for n in ("placing", "running_parts")
    )
    assert "paper.uncovered(" in placing_src and "paper.uncovered(" in running_src
    assert "paper.covered(" not in placing_src + running_src


def test_the_newest_bars_are_asked_read_only_and_read_whole(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    at = 1_794_000_000  # a five-minute mark
    bar = (str(at), "171.1", "171.6", "171.0", "171.5", "1200", "171.3", "40")
    again = (str(at + 300), "171.5", "171.5", "171.2", "171.3", "90", "171.4", "6")
    sent = _gateway(monkeypatch, [FEED, ("17", "1", "from", "to", "2", *bar, *again)])
    got = paper.newest(Line("AAPL", "US", "USD", 1, NO_TAX), "265598", "SMART", 2)
    assert [(b.start.timestamp(), b.close, b.volume) for b in got] == [
        (at, Decimal("171.5"), 1200),
        (at + 300, Decimal("171.3"), 90),
    ]
    # one message only, a question of bars (20), for 600 seconds: nothing places or cancels
    told = sent[0][4:].decode().split(chr(0))
    assert (paper.HOST, paper.PORT) == ("127.0.0.1", 4002) and int(told[0]) in paper.READ_ONLY
    assert (
        len(sent) == 1
        and told[:3] == ["20", "1", "265598"]
        and told[16:19]
        == [
            "5 mins",
            "600 S",
            "0",
        ]
    )


def test_bars_are_asked_at_any_size_and_read_by_the_reader_given(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bar = ("1794000060", "171.1", "171.6", "171.0", "171.5", "7", "171.3", "4")
    sent = _gateway(monkeypatch, [FEED, ("17", "1", "from", "to", "1", *bar)])
    line = Line("AAPL", "US", "USD", 1, NO_TAX)
    got = paper.bars(line, "265598", "SMART", "1 min", 120, lambda fields: fields[0])
    told = sent[0][4:].decode().split(chr(0))
    assert got == ("1794000060",) and told[16:18] == ["1 min", "120 S"]


@pytest.mark.parametrize(
    "answer",
    [
        ("17", "1", "a", "b", "1", "1794000000", "171", "172", "170", "171", "1", "1"),  # short
        ("17", "1", "a", "b", "1", "1794000000", "0", "172", "170", "171", "1", "1", "1"),
        ("17", "1", "a", "b", "1", "1794000100", "171", "172", "170", "171", "1", "1", "1"),
        ("4", "2", "1", "162", "Historical Market Data Service error"),
    ],
)
def test_bars_the_desk_cannot_trust_stop_the_reading(
    monkeypatch: pytest.MonkeyPatch, answer: Sequence[str]
) -> None:
    _gateway(monkeypatch, [answer])
    with pytest.raises((ValueError, ConnectionError)):
        paper.newest(Line("AAPL", "US", "USD", 1, NO_TAX), "265598", "SMART", 1)


def test_a_wait_that_runs_out_names_the_call_and_its_seconds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    link = SimpleNamespace(
        makefile=lambda _mode: nullcontext(None), sendall=print, settimeout=print
    )
    monkeypatch.setattr(socket, "create_connection", lambda *_a, **_k: nullcontext(link))

    def silent(_wire: object, _send: object) -> None:
        raise TimeoutError("timed out")

    with pytest.raises(TimeoutError, match=r"silent waited 7 s at each step: timed out"):
        paper.dial(silent, 7)


class _Gateway(io.BytesIO):
    """A gateway that frees a client id only once it has closed its side: it does so when the
    desk has shut its own and read to the end. It is its own socket, wire and listener."""

    taken = set[str]()

    def __init__(self) -> None:
        super().__init__(_wire(HELLO).getvalue())
        self.mine, self.shut = "", False
        self.fault: type[Exception] | None = None
        self.waits: list[float] = []

    def makefile(self, _mode: str) -> _Gateway:
        return self

    def sendall(self, data: bytes) -> None:
        if data[4:6] == b"71":  # the start: its third field is the client id
            self.mine = data[4:].split(b"\0")[2].decode()
            news = ("4", "2", "-1", "326", "client id already in use", "")
            told = (ACCOUNTS, NEXT, *ENDS) if self.mine not in self.taken else (news,)
            self.taken.add(self.mine)
            at = self.tell()
            self.seek(0, 2)
            self.write(_wire(*told).getvalue())
            self.seek(at)

    def recv(self, size: int) -> bytes:
        return self.read(size)

    def settimeout(self, seconds: float) -> None:
        if self.shut:  # the close's waits only; the steps' own is set before
            self.waits.append(seconds)

    def shutdown(self, _how: int) -> None:
        self.shut = True  # the desk's side is closed: only now does the gateway close its own

    def read(self, size: int | None = -1) -> bytes:
        if self.shut and self.fault:
            raise self.fault("closed")  # a real socket's fault arrives at the read, after the close
        data = super().read(size)
        if data == b"" and size != 0:
            if not self.shut:
                raise TimeoutError("timed out")  # the gateway waits on the desk to hang up
            self.taken.discard(self.mine)  # the gateway's side is closed: the id is free
        return data


def test_a_conversation_back_to_back_under_one_client_id_is_answered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _Gateway.taken.clear()
    monkeypatch.setattr(socket, "create_connection", lambda *_a, **_k: nullcontext(_Gateway()))
    door = paper.Door(paper.DESK)
    assert paper.read(door) == paper.read(door) == Account((), ())
    news = pytest.raises(ConnectionError, match="326: client id already in use")
    _Gateway.taken.add(str(paper.DESK))
    with news:  # a 326 at connect stays a refusal that names it
        paper.read(door)


def test_an_answer_stands_when_the_gateway_resets_or_stays_silent_at_its_close(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for fault in (ConnectionResetError, TimeoutError):
        link = _Gateway()
        link.taken.clear()
        link.fault = fault
        monkeypatch.setattr(
            socket, "create_connection", lambda *_a, link=link, **_k: nullcontext(link)
        )
        assert paper.read(paper.Door(paper.DESK + 1)) == Account((), ())


def test_a_gateway_that_trickles_at_its_close_is_given_the_close_wait_in_all(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Trickle(_Gateway):
        def read(self, size: int | None = -1) -> bytes:
            return super().read(size) or (b"x" if self.shut else b"")

    clock = iter(range(1000))
    monkeypatch.setattr("desk.paper.time", SimpleNamespace(monotonic=lambda: next(clock) * 0.5))
    link = Trickle()
    link.taken.clear()
    monkeypatch.setattr(socket, "create_connection", lambda *_a, **_k: nullcontext(link))
    assert paper.read(paper.Door(paper.DESK)) == Account((), ())
    assert link.waits and max(link.waits) <= paper.CLOSE_SECONDS


def test_the_steps_orders_with_their_fill_waits_and_closes_leave_the_margin_whole() -> None:
    """Failure pattern 24: the step outlasts its orders' waits, each with its close."""
    each = paper.FILL_SECONDS + paper.CLOSE_SECONDS
    assert paper.MAX_ORDERS * each <= paper.STEP_SECONDS - paper.STEP_MARGIN


def test_the_cap_holds_at_a_doubled_fill_wait() -> None:
    """Failure pattern 24: the step outlasts its orders' waits, each with a close, at any tuning."""
    budget = paper.STEP_SECONDS - paper.STEP_MARGIN
    for fill in (paper.FILL_SECONDS, 2 * paper.FILL_SECONDS):
        each = fill + paper.CLOSE_SECONDS
        cap = budget // each
        assert cap * each <= budget < (cap + 1) * each
    each = paper.FILL_SECONDS + paper.CLOSE_SECONDS
    budget -= paper.OTHER_SECONDS  #: the step's other waits, the broker silent
    assert paper.MAX_ORDERS * each <= budget < (paper.MAX_ORDERS + 1) * each


def test_every_question_the_door_can_ask_is_asked_by_the_desk() -> None:
    """No question of the door is asked only by tests: each is sent by desk code outside its
    definition, and the reader of a US line's every trade is gone."""
    assert not hasattr(paper, "trades")
    code = Path(paper.__file__).parent
    text = "\n".join(p.read_text(encoding="utf-8") for p in code.glob("*.py"))
    for name in ("START", "ASK_HOLDINGS", "ASK_ORDERS", "ASK_BARS", "ASK_TRADES", "STOP_TRADES"):
        sends = re.findall(rf"\b{name}\b", text)
        assert len(sends) > 2, f"{name} is asked by no desk code"


def test_a_broker_call_slower_than_half_its_limit_is_named_with_its_time_and_a_quick_one_is_not(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    link = SimpleNamespace(
        makefile=lambda _mode: nullcontext(None),
        sendall=print,
        settimeout=print,
        shutdown=print,
        recv=lambda _n: b"",
    )
    monkeypatch.setattr(socket, "create_connection", lambda *_a, **_k: nullcontext(link))
    now = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    monkeypatch.setattr(paper, "SLOWEST", {})
    limit = max(7, paper.FILL_SECONDS + paper.SECONDS)

    def quick(_wire: object, _send: object) -> None:
        now[0] += limit / 10

    def slow(_wire: object, _send: object) -> None:
        now[0] += limit * 0.6

    paper.dial(quick)
    paper.dial(slow)
    assert paper.slowing() == {slow.__qualname__: pytest.approx(limit * 0.6)}


def stops_of(account: Account, symbol: str, client: int) -> tuple[Resting, ...]:
    """THE STOPS ONE SIDE RESTS ON A TICKER: the account's resting stops on symbol that the
    client id placed (the desk's own, or the zoo's), so two sides' stops on one ticker are told
    apart and one side's is never read, moved or cancelled as the other's."""
    return tuple(
        o
        for o in account.orders
        if o.symbol == symbol and o.kind == "STP" and o.client == str(client)
    )
