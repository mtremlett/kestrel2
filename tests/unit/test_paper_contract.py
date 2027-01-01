"""One contract for the desk's Broker: the pretend broker and the paper account, replayed from
a gateway tape, give the same answers to the same orders (R-RUNNER-142)."""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Sequence
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
import test_placing as tp
from test_paper import FLAT, _account, _but, _gateway, _order, _wire
from test_reports import BOUGHT, BUY, DONE, END, IITU

from desk import book, paper
from desk.broker import Broker, Disconnected, Pretend, Report, Restopping
from desk.orders import Refused, Settings
from desk.store import Bar

DAY, LEVEL = BUY.made.date(), Decimal(33)
BARS = {IITU: (Bar(DAY, Decimal("37.55"), Decimal(39), Decimal(37), Decimal(38), 1),)}
UNDER = _account([tp.HELD], *tp.CHILD)  # 26 held, under the buy's one stop
#: What each kind is told by its gateway for each question, in the order the desk asks them.
PAPER_TAPE: dict[str, list[Sequence[Sequence[str]]]] = {
    "place": [[], tp.EMPTY, tp.FILLING, UNDER, [DONE, ("102",)], [BOUGHT, END], UNDER],
    "unknown": [_account([]), [("102",)], [END]],
    "fills": [[BOUGHT, END]],
    "held": [UNDER, UNDER],
    "restop": [UNDER, tp.RESTS, [tp.ENDED_42]],
    "idle": [_account([])],
}
Tape = Callable[[str], object]


@pytest.fixture(params=["pretend", "paper"])
def desk(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> tuple[Restopping, Tape]:
    """The broker under test, and the tape that tells the paper one what its gateway says."""
    if request.param == "pretend":
        pretend = Pretend(BARS, {})
        pretend.open(DAY)
        return pretend, lambda _: None
    return tp._paper(tp._ready(tmp_path)), lambda ask: _gateway(monkeypatch, *PAPER_TAPE[ask])


def _words(told: Broker | Report) -> tuple[object, ...]:
    """Each fill but for the broker's own execution id, which differs by design."""
    return tuple(
        (f.order_id, f.symbol, f.quantity, f.price, f.day)
        for f in (told.fills if isinstance(told, Report) else told.fills())
    )


def test_a_buy_is_placed_filled_and_left_under_one_stop(desk: tuple[Restopping, Tape]) -> None:
    broker, tape = desk
    tape("unknown")
    assert broker.report(tp.ID) is None  # never received
    tape("place")
    report = broker.place(tp.BUY_IT)
    mine = (tp.ID, "IITU", 26, Decimal("37.55"), DAY)
    assert report.reason is None and report.order_id == tp.ID and len(report.fills) == 1
    tape("fills")
    assert _words(report) == _words(broker) == (mine,)
    tape("held")
    assert tuple(broker.holdings()) == (("IITU", 26),) == tuple(broker.stops())


def test_a_stop_is_moved_and_none_working_is_cancelled(desk: tuple[Restopping, Tape]) -> None:
    broker, tape = desk
    tape("place")
    broker.place(tp.BUY_IT)
    tape("restop")
    broker.restop("IITU", LEVEL)
    tape("held")
    assert tuple(broker.stops()) == (("IITU", 26),)  # still one stop, for all the shares
    tape("idle")
    assert tuple(broker.cancel()) == ()


def test_gateway_news_of_a_broken_link_after_an_order_is_unknown_and_the_kill_switch_stays_off(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root, none, link = (
        tp._ready(tmp_path),
        _account([]),
        ("4", "2", "-1", "2157", "farm broken", ""),
    )
    _gateway(monkeypatch, none, [("102",)], [END], [END], none, none, [], tp.EMPTY, [link], none)
    sent = book.send(root, tp._paper(root), tp.BUY_IT, Settings(Decimal(10_000)))
    assert "2157" in str(sent.reason) and sent.filled == 0
    assert (root / book.GOING).exists()  # the note stays: the next step's recover settles it
    assert book.switch(root)[-1][1] is book.Switch.DRILLED  # and the kill switch is not turned on
    with pytest.raises(Disconnected, match="2110"):
        paper.other(["4", "2", "-1", "2110", "link broken", ""])


def test_a_cancel_the_broker_is_silent_on_is_settled_by_the_account_and_the_kill_switch_stays_off(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The place's cancel goes unanswered; the account read again names the order."""
    idle, paper_ = _account([tp.HELD], *tp.CHILD), tp._paper(tp._ready(tmp_path))
    ended = [_but(DONE, 77, "Cancelled"), ("102",)]
    start: list[Sequence[Sequence[str]]] = [[], tp.BARE, [tp.CHILD[1]], []]
    # gone: among the day's ended ones, the send goes on as for any cancelled buy
    _gateway(monkeypatch, *start, idle, ended, idle, ended, [END], idle, [tp.ENDED_42], silent=True)
    assert "withdrawn by the desk" in str(paper_.place(tp.BUY_IT).reason)
    # unsettled, the account is read once more for a part filled: none was, so no stop is sent
    # still working: Disconnected, which the send path keeps its note for, never the switch
    working = _account([tp.HELD], *_order("41", "BUY MKT", tp.ID, "Submitted"))
    _gateway(monkeypatch, *start, working, working, silent=True)
    with pytest.raises(Disconnected, match=r"still lists it working; it is cancelled at the next"):
        paper_.place(tp.BUY_IT)
    # known nowhere: the silence itself, an unknown the switch is pulled for
    _gateway(monkeypatch, *start, idle, [("102",)], idle, silent=True)
    with pytest.raises(TimeoutError):
        paper_.place(tp.BUY_IT)


def test_a_sale_under_two_of_the_desks_own_stops_cancels_both_and_sells(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    broker = tp._paper(tp._ready(tmp_path))
    stops = [_order(n, "SELL STP 3600.0", f"{tp.ID}-stop{n}", "PreSubmitted", 13) for n in "78"]
    two = _account([tp.HELD, FLAT], *stops[0], *stops[1])
    gone = [tp.ENDED_7, _order("8", "SELL STP", "x", "Cancelled", 0)[1]]
    flat = _account([_but(FLAT, 14, "5")])
    sold: list[Sequence[Sequence[str]]] = [
        [_but(tp.MINE[1], 2, "Filled")],
        flat,
        [DONE, ("102",)],
        [tp.SOLD, END],
        flat,
    ]
    sent = _gateway(monkeypatch, [], two, gone, tp.BARE, *sold)
    assert broker.place(tp.SALE).reason is None
    cancels = _wire(("4", "1", "7", "")).getvalue() + _wire(("4", "1", "8", "")).getvalue()
    assert (
        any(cancels in one for one in sent) and tp.PLACED in sent
    )  # both cancelled, then the sale
    # stops covering more shares than are held are still refused, named
    more = _account(
        [tp.HELD], *_order("7", "SELL STP", f"{tp.ID}-stop7", "PreSubmitted", 20), *stops[1]
    )
    _gateway(monkeypatch, [], more)
    with pytest.raises(Refused, match="not settled"):
        broker.place(tp.SALE)


def test_an_order_with_a_limit_goes_to_the_broker_as_a_limit_order_at_its_price_and_one_without_stays_at_the_market(  # noqa: E501  the card fixes this name
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    kinds = []
    for order in (
        tp.BUY_IT,
        replace(tp.BUY_IT, limit=Decimal("36.5")),
        replace(tp.SALE, limit=Decimal("41.25")),
    ):
        sent = _gateway(monkeypatch, *PAPER_TAPE["place"])
        broker = tp._paper(tp._ready(tmp_path))
        with contextlib.suppress(IndexError):  # the tape ends before the order's last read
            broker.place(order)
        kinds.append(b"\0".join(sent).split(b"\0"))
    market, buy, sale = kinds
    assert b"MKT" in market and b"LMT" not in market
    assert (
        buy[buy.index(b"LMT") + 1 : buy.index(b"LMT") + 4] == [b"3650", b"", b"DAY"]
        and b"MKT" not in buy
        and b"STP" in buy
    )
    assert sale[sale.index(b"LMT") + 1] == b"4125"


def test_a_limit_goes_to_the_broker_on_its_lines_price_step_and_in_its_unit_as_its_stop_does(  # noqa: E501 the card names this check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # 18 Dec 11:51-16:03: five London limits refused, 110 "does not conform to the minimum price
    # variation" (SGLN, IITU, EQQQ): the limit went raw, in pounds and off its step
    prices = []
    for order in (
        replace(tp.BUY_IT, limit=Decimal("36.507")),
        replace(tp.SALE, limit=Decimal("41.25")),
    ):
        sent = _gateway(monkeypatch, *PAPER_TAPE["place"])
        broker = tp._paper(tp._ready(tmp_path))
        with contextlib.suppress(IndexError):  # the tape ends before the order's last read
            broker.place(order)
        words = b"\0".join(sent).split(b"\0")
        prices.append(Decimal(words[words.index(b"LMT") + 1].decode()))
    assert prices == [Decimal(3650), Decimal(4125)]  # IITU is priced in pence, on a penny step
