"""What the paper broker reports: today's fills and ended orders read exactly as the gateway
gives them, the desk's own fills under the broker's id and priced in the line's currency,
and the desk's own fills, orders and stops told from anyone else's."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest
from test_paper import AAPL_STOP, ACCOUNTS, FEED, HELLO, READY, STATUS, STOP, _but, _wire

from desk import paper, reports
from desk.broker import Fill
from desk.lines import NO_TAX, Line
from desk.listing import Listing, Unlisted
from desk.reports import Ended, Execution, Fills, Orders

IITU, AAPL = Line("IITU", "LSE", "GBP", 1, NO_TAX), Line("AAPL", "US", "USD", 1, NO_TAX)
SMGB = Line("SMGB", "LSE", "GBP", 1, NO_TAX)
CENT = ((Decimal(0), Decimal("0.01")),)
LISTED: dict[str, Listing | Unlisted] = {
    "IITU": Listing(IITU, "212969319", "LSEETF", 100, CENT),  # priced in pence at the broker
    "AAPL": Listing(AAPL, "265598", "NASDAQ", 1, CENT),
    "SMGB": Unlisted(SMGB, "the broker lists 0 contracts under the name"),
}
#: Fills in the shape the real gateway gave on 13 November 2026 (twenty-one that day, all the
#: old desk's): the time on the exchange's own clock, the price as the broker writes it, each
#: fill's fee noted after them all. The account's code, the ids and the amounts are changed, the
#: client and reference made the desk's own (a buy in London, in pence, and a stop's sale), and
#: AAPL's local name, so that a reader taking it for the symbol is caught.
BOUGHT = (
    "11|1|2872|212969319|IITU|STK||0.0|||LSEETF|GBP|IITU|EUE2|0000e859.6553f2a1.01.01|"
    "20261113 09:22:06 MET|DU0000001|LSEETF|BOT|26|3755.00|1234567|222|0|26|3755.00|"
    "20261113-rsi2-IITU||||2"
).split("|")
SOLD = (
    "11|1|2852|265598|AAPL|STK||0.0|||IBKRATS|USD|AAPL.O|NMS|0000dc8f.6553f2a9.01.01|"
    "20261113 09:30:11 US/Eastern|DU0000001|IBKRATS|SLD|10|171.5|1234570|222|0|10|171.5|"
    "20261112-rsi2-AAPL-stop||||1"
).split("|")
UNSET = "1.7976931348623157E308"  #: the broker's own way of writing "no number"
FEE = ("59", "1", BOUGHT[14], "3.0", "GBP", UNSET, UNSET, "")
END = ("55", "1", "1")
#: An ended order in the shape of the 38 the real gateway listed on 13 November 2026, the
#: account's code, the ids and the amounts changed and the reference made the desk's own. It
#: was bought whole: the shares the list gives as the order's (place 13) are those never done.
DONE = (
    "101|212969319|IITU|STK||0|?||SMART|GBP|IITU|EUE2|BUY|0|MKT|0.0|0.0|DAY||DU0000001||0|"
    "20261113-rsi2-IITU|1234571|0|0|0||||||||0|||0||-1||||||2147483647|0|0||3|0||0|None||0|0|0||"
    f"0|0||||0|0|0|2147483647|2147483647||||IB|0|0||0|Filled|0|0|0|{UNSET}|{UNSET}|0|1|0||26|"
    "2147483647|0|Not an insider or substantial shareholder|0|0|0|20261113 09:22:06 MET|"
    "Filled Size: 26|||||"
).split("|")
#: Cancelled with ten of 26 done: a shape made up, for none part done has been seen.
CUT = _but(_but(_but(DONE, 13, "16"), 77, "Cancelled"), 87, "10")
WHOLE = Ended("20261113-rsi2-IITU", "Filled", Decimal(26), Decimal(0))
DAY = date(2026, 11, 13)
DOOR = paper.Door(paper.DESK)
#: Those two fills as the desk should read them: its own client's, on the paper account.
LONDON = ("212969319", "IITU", Decimal(26), Decimal("3755.00"), datetime(2026, 11, 13, 9, 22, 6))
NEW_YORK = ("265598", "AAPL", Decimal(-10), Decimal("171.5"), datetime(2026, 11, 13, 9, 30, 11))
BUY = Execution(BOUGHT[14], "222", "20261113-rsi2-IITU", "DU0000001", *LONDON, "MET")
SALE = Execution(SOLD[14], "222", "20261112-rsi2-AAPL-stop", "DU0000001", *NEW_YORK, "US/Eastern")
OURS = replace(AAPL_STOP, client="222")  # the desk's own stop: its client, its order id
#: The broker's other words for where an order stands: in none of them is a stop protecting.
NOT_HELD = "PendingSubmit ApiPending PendingCancel Inactive Cancelled ApiCancelled Filled submitted"


def _read(*messages: Sequence[str]) -> tuple[tuple[Execution, ...], list[bytes]]:
    sent: list[bytes] = []
    return reports.converse(_wire(HELLO, ACCOUNTS, READY, *messages), sent.append, DOOR), sent


def test_todays_fills_are_read_as_the_gateway_gives_them_and_only_a_question_is_sent() -> None:
    # the gateway's next free number reads as the list's end does, but for its kind: no end
    fills, sent = _read(FEED, BOUGHT, READY, FEE, SOLD, END)
    assert fills == (BUY, SALE)
    # after the greeting and the start: every client's fills on the account, and no order
    assert sent[2:] == [_wire("7|3|1|0||||||".split("|")).getvalue()]
    assert _read(END)[0] == ()  # a day with no fill is an answer, and whole
    assert _read(BOUGHT, BOUGHT, END)[0] == (BUY, BUY)  # as given: whose it is comes after
    # what the gateway tells unasked of an order while it is read (the order, its state, a
    # fill under no question's number, its fee) answers nothing, and is passed over
    assert _read(STOP, STATUS, _but(SOLD, 1, "-1"), FEE, BOUGHT, END)[0] == (BUY,)


def test_the_desks_own_fills_are_the_ledgers_priced_in_the_lines_currency() -> None:
    named = replace(BUY, symbol="iitu")  # a line is known by the broker's number for it
    later = replace(BUY, execution_id="0000e859.6553f2a1.02.01", shares=Decimal(-26))
    eve = replace(SALE, execution_id="E", made=datetime(2026, 11, 12, 15, 59, 30))
    ledger = (
        # 3755 pence at the broker is 37.55 pounds on the desk's line
        Fill(BUY.execution_id, "20261113-rsi2-IITU", "IITU", 26, Decimal("37.55"), DAY),
        # a fill's day is its own, on its exchange's clock: never the day it was read on
        Fill("E", "20261112-rsi2-AAPL-stop", "AAPL", -10, Decimal("171.5"), date(2026, 11, 12)),
        Fill(SALE.execution_id, "20261112-rsi2-AAPL-stop", "AAPL", -10, Decimal("171.5"), DAY),
        Fill(later.execution_id, "20261113-rsi2-IITU", "IITU", -26, Decimal("37.55"), DAY),
    )
    # each line's fills in the order made; New York's clock is not London's to be set against
    assert reports.fills((named, eve, SALE, later), LISTED, DOOR) == Fills(ledger, ())
    plain = reports.fills(
        (replace(BUY, execution_id="A"), replace(BUY, execution_id="B")), LISTED, DOOR
    )
    assert [fill.execution_id for fill in plain.ours] == ["A", "B"]  # no last part: two fills


@pytest.mark.parametrize(
    "theirs",
    [
        replace(BUY, client="31"),  # another program, though under an order id of the desk's
        replace(BUY, client="0"),  # a hand at the broker's own screen
        replace(BUY, ref=""),  # the desk's client, under no order id of the desk's
        replace(BUY, ref=" "),
        replace(BUY, client="2222"),
        # not the desk's to read: no line of its own, a part of a share, another clock
        replace(BUY, client="31", contract="999", shares=Decimal("0.5"), clock="Asia/Tokyo"),
    ],
)
def test_a_fill_not_the_desks_own_is_kept_apart_as_the_broker_gave_it(theirs: Execution) -> None:
    late = replace(SALE, client="31")
    told = reports.fills(
        (theirs, SALE, late, late), LISTED, DOOR
    )  # theirs to explain, twice or not
    assert told.others == (theirs, late, late) and [fill.symbol for fill in told.ours] == ["AAPL"]


def test_a_fill_on_a_line_the_account_held_when_the_rehearsal_began_is_not_the_rehearsals() -> None:
    # 18 Nov 3LGO: the real desk's buy, its client and order id, read by a door with it apart
    real = replace(BUY, symbol="3LGO", shares=Decimal(9), ref="20261118-bollinger_pullback-3LGO")
    rehearsal = paper.Door(paper.DESK, paper.Apart(frozenset({"3LGO STK GBP"})))
    assert reports.fills((real,), LISTED, rehearsal) == Fills((), (real,))
    assert not reports.ours(rehearsal, real.client, real.ref, real.symbol)
    assert reports.ours(DOOR, real.client, real.ref, real.symbol)  # no apart: the desk's own


@pytest.mark.parametrize(
    ("fills", "saying"),
    [
        ((replace(BUY, shares=Decimal("25.5")),), "whole shares"),  # the desk orders whole shares
        # a day told on another clock than its exchange's may not be its session's day
        ((replace(BUY, clock="US/Eastern"),), "exchange's clock"),
        ((replace(SALE, clock="MET"),), "exchange's clock"),
        ((replace(BUY, clock="Asia/Tokyo"),), "exchange's clock"),
        # a line's fills out of the order made would close a sale against a buy not yet made
        ((BUY, replace(BUY, execution_id="B", made=datetime(2026, 11, 13, 9, 22, 5))), "before"),
        ((BUY, replace(BUY, execution_id="B", made=datetime(2026, 11, 12, 16, 0))), "before"),
        ((BUY, SALE, BUY), "0000e859.6553f2a1.01"),  # one fill given twice: counted once only
    ],
)
def test_a_fill_of_the_desks_own_that_it_cannot_give_whole_and_once_stops_the_reading(
    fills: tuple[Execution, ...], saying: str
) -> None:
    with pytest.raises(ValueError, match=saying):
        reports.fills((SALE, *fills), LISTED, DOOR)


def test_a_fill_on_an_unlisted_line_is_named_alone_and_every_listed_lines_fills_are_still_read() -> (  # noqa: E501 - the box's named check
    None
):
    gone = replace(BUY, contract="458512497", symbol="SMGB", execution_id="GONE")
    told = reports.fills((SALE, gone, replace(BUY, contract="999")), LISTED, DOOR)
    assert told.ours == reports.fills((SALE,), LISTED, DOOR).ours
    assert [(x.symbol, x.execution_id) for x in told.unlisted][0] == ("SMGB", "GONE")
    assert len(told.unlisted) == 2 and not told.others


def test_a_corrected_fill_is_read_once_at_its_latest_version_and_a_repeat_still_raises() -> None:
    fixed = replace(
        BUY, execution_id="0000e859.6553f2a1.01.02", price=BUY.price + 1, shares=BUY.shares + 1
    )
    alone = reports.fills((fixed,), LISTED, DOOR).ours
    assert alone[0].quantity == int(BUY.shares) + 1 and alone[0].execution_id.endswith(".02")
    for given in ((BUY, fixed), (fixed, BUY)):
        assert reports.fills(given, LISTED, DOOR).ours == alone
    with pytest.raises(ValueError, match="twice"):
        reports.fills((BUY, fixed, fixed), LISTED, DOOR)


@pytest.mark.parametrize(
    ("messages", "error", "saying"),
    [
        ((BOUGHT,), ConnectionError, "hung up"),
        ((BOUGHT[:-1], END), ValueError, "shape"),
        (([*BOUGHT, ""], END), ValueError, "shape"),
        ((_but(BOUGHT, 1, "2"), END), ValueError, "does not read"),  # another question's answer
        ((BOUGHT, ("55", "1", "2")), ValueError, "does not read"),
        ((BOUGHT, ("99", "1"), END), ValueError, "99"),
        ((BOUGHT, ("4", "2", "1", "321", "no such question", "")), ConnectionError, "321"),
        ((BOUGHT, ("4", "2", "-1", "1100", "lost", "")), ConnectionError, "1100"),
        ((_but(BOUGHT, 16, "UD654321"), END), paper.NotPaper, "UD654321"),
        ((_but(BOUGHT, 18, "SSHORT"), END), ValueError, "SSHORT"),
        ((_but(BOUGHT, 18, ""), END), ValueError, "cannot trust"),
        ((_but(BOUGHT, 15, "20261113-08:22:06"), END), ValueError, "20261113-08:22:06"),
        ((_but(BOUGHT, 15, "1794556807"), END), ValueError, "1794556807"),
        ((_but(BOUGHT, 15, "20261113"), END), ValueError, "cannot trust"),
        ((_but(BOUGHT, 15, ""), END), ValueError, "cannot trust"),
        ((_but(BOUGHT, 15, "20261113 09:22:06"), END), ValueError, "cannot trust"),  # no clock
        ((_but(BOUGHT, 15, "20261113 09:22:06 "), END), ValueError, "cannot trust"),
        ((_but(BOUGHT, 15, "20261113  09:22:06"), END), ValueError, "cannot trust"),
        ((_but(BOUGHT, 15, "20261113 09:22:06  MET"), END), ValueError, "cannot trust"),
        ((_but(BOUGHT, 15, "20261132 09:22:06 MET"), END), ValueError, "20261132"),  # no such day
        ((_but(BOUGHT, 15, "20261113 24:22:06 MET"), END), ValueError, "24:22:06"),
        ((_but(BOUGHT, 14, ""), END), ValueError, "cannot trust"),
        ((_but(BOUGHT, 19, "0"), END), ValueError, "cannot trust"),
        ((_but(BOUGHT, 19, "-26"), END), ValueError, "cannot trust"),
        ((_but(BOUGHT, 19, "NaN"), END), ValueError, "NaN"),
        ((_but(BOUGHT, 19, "1_0"), END), ValueError, "plain number"),
        ((_but(BOUGHT, 19, ""), END), ValueError, "plain number"),
        ((_but(BOUGHT, 20, "0.0"), END), ValueError, "cannot trust"),
        ((_but(BOUGHT, 20, "-3755.0"), END), ValueError, "cannot trust"),
        ((_but(BOUGHT, 20, "Infinity"), END), ValueError, "Infinity"),
        ((_but(BOUGHT, 20, UNSET), END), ValueError, "plain number"),
        ((_but(BOUGHT, 20, "3755."), END), ValueError, "plain number"),
        ((_but(BOUGHT, 20, "٣755"), END), ValueError, "plain number"),  # no digit of ours
    ],
)
def test_an_answer_the_desk_cannot_trust_stops_the_reading(
    messages: tuple[Sequence[str], ...], error: type[Exception], saying: str
) -> None:
    with pytest.raises(error, match=saying):
        _read(*messages)


def test_the_days_ended_orders_are_read_as_the_gateway_lists_them() -> None:
    def read(*messages: Sequence[str]) -> tuple[Ended, ...]:
        return reports.finished(_wire(HELLO, ACCOUNTS, READY, *messages), lambda _: None, DOOR)

    cut = Ended(WHOLE.ref, "Cancelled", Decimal(10), Decimal(16))
    assert read(FEED, DONE, CUT, DONE, ("102",)) == (WHOLE, cut, WHOLE)
    assert read(("102",)) == ()  # a day on which no order ended
    assert read(STOP, STATUS, _but(BOUGHT, 1, "-1"), FEE, DONE, ("102",)) == (WHOLE,)  # unasked
    untrusted: list[tuple[list[Sequence[str]], type[Exception], str]] = [
        ([DONE], ConnectionError, "hung up"),
        ([DONE[:-1], ("102",)], ValueError, "shape"),
        ([[*DONE, ""], ("102",)], ValueError, "shape"),
        ([DONE, ("102", "1")], ValueError, "does not read"),
        ([DONE, END], ValueError, "does not read"),  # the end of another list
        ([_but(DONE, 19, "U7654321"), ("102",)], paper.NotPaper, "U7654321"),
        ([_but(DONE, 87, UNSET), ("102",)], ValueError, "plain number"),
        ([_but(DONE, 13, ""), ("102",)], ValueError, "plain number"),
        ([_but(DONE, 77, UNSET), ("102",)], ValueError, "shape"),  # no word where its state is
    ]
    for messages, error, saying in untrusted:
        with pytest.raises(error, match=saying):
            read(*messages)


def test_a_fill_and_a_stop_under_the_zoos_client_are_the_desks_own() -> None:
    zoo = str(paper.ZOO_CLIENT)
    sale, stop = replace(SALE, client=zoo), replace(OURS, client=zoo)
    assert reports.fills((sale,), LISTED, DOOR).others == (sale,)  # a side's own door: exact
    assert reports.fills((sale,), LISTED, DOOR, zoo=True).others == ()
    told = reports.orders((stop,), LISTED, DOOR, zoo=True)
    assert told == Orders((("AAPL", Decimal(10)),), (), ())
    assert reports.orders((stop,), LISTED, DOOR).others == (stop,)
    assert reports.orders((OURS,), LISTED, paper.Door(paper.ZOO_CLIENT), zoo=True).others == ()
    assert reports.orders((replace(OURS, client="223"),), LISTED, DOOR, zoo=True).others != ()


def test_the_desks_own_orders_and_stops_are_told_from_anyone_elses() -> None:
    buying = replace(OURS, broker_id="8", contract="212969319", action="BUY", kind="MKT")
    limit = replace(OURS, broker_id="9", kind="STP LMT")  # to sell, but no plain stop
    assert reports.stop_to_sell(OURS) and not reports.stop_to_sell(limit)
    covering = replace(OURS, broker_id="10", action="BUY")  # a stop, but to buy
    hand = replace(OURS, ref="", contract="999")  # the desk's client, no order id of the desk's
    part = replace(OURS, broker_id="11", state="Submitted", left=Decimal(4), symbol="aapl")
    # listed as open, but the broker is not holding it: not yet taken, refused, going or gone
    idle = tuple(replace(OURS, broker_id=s, state=s) for s in (*NOT_HELD.split(), ""))
    resting = (AAPL_STOP, OURS, buying, hand, limit, part, covering, *idle)
    assert reports.orders(resting, LISTED, DOOR) == Orders(
        # entry by entry, never added up; for the shares still to be sold; known by its number
        stops=(("AAPL", Decimal(10)), ("AAPL", Decimal(4))),
        unsettled=(buying, limit, covering, *idle),
        others=(AAPL_STOP, hand),  # another client's, though under an order id of the desk's
    )
    assert reports.orders((), LISTED, DOOR) == Orders((), (), ())
    # the desk's own, stop or not, on no line the broker lists for it: never told as a stop that
    # protects, and the day's check names it or raises (test_clearance.py, test_running_parts.py)
    for unknown in (replace(OURS, contract="999"), replace(buying, contract="458512497")):
        assert reports.orders((unknown, OURS), LISTED, DOOR) == Orders(
            (("AAPL", Decimal(10)),), (unknown,), ()
        )
        assert reports.adrift((unknown, OURS, AAPL_STOP), LISTED, DOOR) == (unknown,)


def test_the_fills_are_asked_through_the_one_door(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[bytes] = []
    wire = _wire(HELLO, ACCOUNTS, READY, BOUGHT, SOLD, END)
    monkeypatch.setattr(paper, "dial", lambda talk: talk(wire, sent.append))
    assert reports.read(DOOR) == (BUY, SALE) and len(sent) == 3


def test_each_broker_reading_given_a_wait_waits_that_long_and_one_not_given_waits_the_usual(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    waits: list[float | None] = []

    def dial(_talk: object, seconds: float | None = None) -> tuple[object, ...]:
        waits.append(seconds)
        return ()

    monkeypatch.setattr(paper, "dial", dial)
    readers = (paper.whole, paper.read, reports.read, reports.ended)
    for reader in readers:
        reader(DOOR, seconds=200)
    assert waits == [200] * len(readers)
    waits.clear()
    for reader in readers:
        reader(DOOR)
    assert waits == [None] * len(readers)
