"""One contract for the desk's Broker: the pretend broker and the paper account, replayed from
a gateway tape, give the same answers to the same orders (R-RUNNER-142)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from decimal import Decimal
from pathlib import Path

import pytest
import test_placing as tp
from test_paper import _account, _but, _gateway, _order
from test_reports import BOUGHT, BUY, DONE, END, IITU

from desk import book, book_parts2, paper, placing
from desk.broker import Broker, Disconnected, Fill, Pretend, Report, Restopping
from desk.orders import Settings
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


def test_two_buys_of_one_line_filled_together_are_each_judged_by_their_own_fills_and_stop(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """17 Dec 15:10: the account's line went 0 to 31 as this buy (26) and another's (5) filled
    together; the other's shares are a fill's, so no fault. Shares no fill names still are."""
    other = _but(_but(_but(BOUGHT, 14, "x.1"), 19, "5"), 26, "20261113-ibs-IITU")
    two = _account([_but(tp.HELD, 14, "31")], *tp.CHILD)
    paper_ = tp._paper(tp._ready(tmp_path))
    _gateway(monkeypatch, [], tp.EMPTY, tp.FILLING, two, [DONE, ("102",)], [BOUGHT, other, END],
             two, tp.RESTS, [tp.ENDED_42])  # fmt: skip
    assert paper_.place(tp.BUY_IT).reason is None
    three = _account([_but(tp.HELD, 14, "34")], *tp.CHILD)  # 3 shares no fill explains
    _gateway(
        monkeypatch, [], tp.EMPTY, tp.FILLING, three, [DONE, ("102",)], [BOUGHT, other, END], three
    )
    with pytest.raises(placing.Unprotected, match="do not agree"):
        paper_.place(tp.BUY_IT)
    # a fill the ledger held before the send is in the shares the line began with, never again
    book_parts2._record(tmp_path, [Fill("x.1", "20261113-ibs-IITU", "IITU", 5, Decimal(1), DAY)])  # noqa: SLF001
    _gateway(
        monkeypatch, [], tp.EMPTY, tp.FILLING, two, [DONE, ("102",)], [BOUGHT, other, END], two
    )
    with pytest.raises(placing.Unprotected, match="do not agree"):
        paper_.place(tp.BUY_IT)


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
    _gateway(monkeypatch, none, [("102",)], [END], [END], none, none, [], tp.EMPTY, [link])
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
    # still working: Disconnected, which the send path keeps its note for, never the switch
    working = _account([tp.HELD], *_order("41", "BUY MKT", tp.ID, "Submitted"))
    _gateway(monkeypatch, *start, working, silent=True)
    with pytest.raises(Disconnected, match=r"still lists it working; it is cancelled at the next"):
        paper_.place(tp.BUY_IT)
    # known nowhere: the silence itself, an unknown the switch is pulled for
    _gateway(monkeypatch, *start, idle, [("102",)], silent=True)
    with pytest.raises(TimeoutError):
        paper_.place(tp.BUY_IT)
