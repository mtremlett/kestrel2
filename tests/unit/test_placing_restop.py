"""placing: a resting stop moved at the paper broker, through the same fake gateway."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from test_paper import _account, _but, _gateway, _order, _wire
from test_placing import (
    ACCOUNT,
    AT,
    AT_STOP,
    BARE,
    BUY_IT,
    CANCEL_7,
    CHILD,
    EMPTY,
    ENDED_7,
    ENDED_42,
    FILL,
    FILLING,
    HELD,
    ID,
    RESTS,
    SALE,
    _msg,
    _paper,
    _ready,
)
from test_reports import BOUGHT, DONE, END, LISTED

from desk import conformance, history, live, paper, placing
from desk.orders import Refused


def test_a_resting_stop_is_moved_with_the_new_one_sent_before_the_old_is_cancelled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    old = _account([HELD], *_order("7", "SELL STP 3600.0", f"{ID}-stop", "PreSubmitted"))
    sent = _gateway(monkeypatch, old, RESTS, [ENDED_7])
    _paper().restop("IITU", Decimal("33"))
    lower = _msg(AT_STOP | {20: "3300.00", 1: "41"})
    assert sent == [ACCOUNT, lower, CANCEL_7]  #: one stop rests, the new one sent first
    sent = _gateway(monkeypatch, old)
    _paper().restop("IITU", Decimal("36.007"))
    assert sent == [ACCOUNT]  #: the same level sends nothing
    sent = _gateway(monkeypatch, BARE)
    with pytest.raises(ValueError, match="0 stops"):
        _paper().restop("IITU", Decimal("33"))


def test_the_zoos_stop_moves_and_cancels_and_the_desks_rests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert paper.ZOO_CLIENT not in {paper.DESK, conformance.CLIENT, history.CLIENT, live.CLIENT}
    desk = _order("7", "SELL STP 3600.0", f"{ID}-stop", "PreSubmitted", 25)  #: 26 held: 25 and 1
    zoo = _order("8", "SELL STP 3600.0", f"{ID}-stop", "PreSubmitted", 1, str(paper.ZOO_CLIENT))
    both = _account([HELD], *desk, *zoo)
    held = _order("41", "SELL STP", f"{ID}-stop", "PreSubmitted", 1, str(paper.ZOO_CLIENT))[1]
    ended = _order("8", "SELL STP", "x", "Cancelled", 0, str(paper.ZOO_CLIENT))[1]
    cancel = _wire(("4", "1", "8", "")).getvalue()
    sent = _gateway(monkeypatch, both, [held], [ended])
    _paper().restop("IITU", Decimal("33"), zoo=True)
    assert sent == [
        ACCOUNT,
        _msg(AT_STOP | {20: "3300.00", 1: "41", 17: "1"}),
        cancel,
    ]  #: for its one share
    sent = _gateway(monkeypatch, both, [ended])
    _paper().cancel_stop("IITU", zoo=True)
    assert sent == [ACCOUNT, cancel]  #: the zoo's alone; the desk's 7 is never sent a cancel
    sent = _gateway(monkeypatch, _account([HELD], *zoo))
    with pytest.raises(ValueError, match="no stop rests"):
        _paper().cancel_stop("IITU")  #: the desk has none: the zoo's is not taken for it
    assert sent == [ACCOUNT]


def test_the_stops_of_both_sides_are_listed_as_the_pretend_broker_lists_them(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    desk = _order("7", "SELL STP 3600.0", f"{ID}-stop", "PreSubmitted", 25)
    zoo = _order("8", "SELL STP 3600.0", f"{ID}-stop", "PreSubmitted", 1, str(paper.ZOO_CLIENT))
    _gateway(monkeypatch, _account([HELD], *desk, *zoo))
    assert _paper().stops() == (("IITU", Decimal(25)), ("IITU", Decimal(1)))
    _gateway(monkeypatch, _account([HELD], *zoo))
    assert _paper().stops() == (("IITU", Decimal(1)),)  #: the zoo's alone, the desk's none


def test_a_zoo_buys_stop_rests_on_the_zoos_side_and_is_moved_there(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    zoo, zid = str(paper.ZOO_CLIENT), "20261113-zoo_rsi2-IITU"
    stop = _order("42", "SELL STP 3600.0", f"{zid}-stop", "PreSubmitted", client=zoo)
    filling = [*_order("41", "BUY MKT", zid, "Submitted", client=zoo), *stop]
    filling += [_order("41", "BUY MKT", zid, "Filled", 0, zoo)[1]]
    bought = _but(_but(BOUGHT, 22, zoo), 26, zid)
    under = _account([HELD], *stop)  #: the zoo's stop rests; the desk has none
    did = [[_but(DONE, 22, zid), ("102",)], [bought, END]]
    sent = _gateway(monkeypatch, [], EMPTY, filling, under, *did, under)
    told = _paper(_ready(tmp_path)).place(replace(BUY_IT, order_id=zid))
    assert told.fills and told.fills[0].order_id == zid
    assert sent[-1] == ACCOUNT  #: read last; the zoo's stop is its own: none is sent or cancelled
    assert len(sent) == 7  #: the knock, the line, the buy and stop, and the reads: no stop moved
    held = _order("41", "SELL STP", f"{zid}-stop", "PreSubmitted", 26, zoo)[1]
    ended = [_order("42", "SELL STP", "x", "Cancelled", 0, zoo)[1]]
    sent = _gateway(monkeypatch, under, [held], ended)
    _paper().restop("IITU", Decimal("33"), zoo=True)  #: moved on the zoo's side: the desk's none
    assert sent[0] == ACCOUNT and sent[1] == _msg(
        AT_STOP | {20: "3300.00", 1: "41", 26: f"{zid}-stop"}
    )
    _gateway(monkeypatch, under)
    assert _paper().stops() == (("IITU", Decimal(26)),)  #: listed on the zoo's side too
    working = _account([HELD], *_order("43", "BUY MKT", zid, "Submitted", client=zoo))
    gone = [_order("43", "BUY MKT", zid, "Cancelled", 0, zoo)[1]]
    sent = _gateway(monkeypatch, working, gone)
    assert _paper().cancel() == (zid,)  #: the kill switch takes the zoo's working buy down too
    assert sent == [ACCOUNT, _wire(("4", "1", "43", "")).getvalue()]
    sent = _gateway(monkeypatch, working)
    other = placing.Paper(LISTED, tmp_path, lambda: AT, paper.Door(conformance.CLIENT))
    assert other.cancel() == () and sent == [ACCOUNT]  #: another door never cancels the zoo's


def test_a_stops_move_counts_the_other_sides_cover_through_paper_covered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    desk = _order("7", "SELL STP 3600.0", f"{ID}-stop", "PreSubmitted", 25)
    zoo = _order("8", "SELL STP 3600.0", f"{ID}-stop", "PreSubmitted", 1, str(paper.ZOO_CLIENT))
    asked: list[int] = []

    def planted(*args: object) -> Decimal:
        asked.append(int(str(args[2])))
        return Decimal(20)

    monkeypatch.setattr(paper, "covered", planted)
    held = _order("41", "SELL STP", f"{ID}-stop", "PreSubmitted", 6)[1]
    sent = _gateway(monkeypatch, _account([HELD], *desk, *zoo), [held], [ENDED_7])
    _paper().restop("IITU", Decimal("33"))
    assert asked == [paper.ZOO_CLIENT]  #: the other side's cover is asked of paper.covered
    assert _msg(AT_STOP | {20: "3300.00", 1: "41", 17: "6"}) in sent  #: 26 held less 20


def test_a_desk_buy_beside_the_zoos_shares_rests_a_stop_for_its_own_shares_alone(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    zoo = _order(
        "8",
        "SELL STP 3600.0",
        "20261113-zoo_rsi2-IITU-stop",
        "PreSubmitted",
        1,
        str(paper.ZOO_CLIENT),
    )
    before = _account([_but(HELD, 14, "1")], *zoo)  #: the zoo holds one share under its own stop
    after = _account([_but(HELD, 14, "27")], *CHILD, *zoo)  #: the desk bought 26 beside it
    did = [[DONE, ("102",)], [BOUGHT, END]]
    sent = _gateway(monkeypatch, [], before, FILLING, after, *did, after)
    assert _paper(_ready(tmp_path)).place(BUY_IT).fills == (FILL,)
    assert sent[6:] == [ACCOUNT]  #: the desk's stop for 26 stands: none for 27 is sent
    sold = _gateway(monkeypatch, [], before)  #: a sale beside the zoo's stop is still refused
    with pytest.raises(Refused, match="open at the broker on IITU"):
        _paper(_ready(tmp_path)).place(SALE)
    assert sold == [b"", ACCOUNT]
    stale = _account([_but(HELD, 14, "0")], *zoo)  #: the zoo's stop over shares nobody holds
    _gateway(monkeypatch, [], stale)
    with pytest.raises(Refused, match="cover 1 shares and the account holds 0"):
        _paper(_ready(tmp_path)).place(BUY_IT)
    old = _order("7", "SELL STP", "b-stop", "PreSubmitted")
    was = _account([_but(HELD, 14, "11")], *old, *zoo)  #: the desk's ten under its old stop
    more = _account([_but(HELD, 14, "37")], *CHILD, *old, *zoo)
    sent = _gateway(monkeypatch, [], was, FILLING, more, *did, more, RESTS, [ENDED_7, ENDED_42])
    assert _paper(_ready(tmp_path)).place(BUY_IT).fills == (FILL,)
    assert _msg(AT_STOP | {17: "36"}) in sent  #: 37 held less the zoo's one
    short, still = _account([_but(HELD, 14, "-3")]), _account([_but(HELD, 14, "-2")])
    one = [
        _but(BOUGHT, 19, "1"),
        END,
    ]  #: a buy of one that leaves the line short: no stop, no fault
    filled = _order("41", "BUY MKT", ID, "Filled", 0)[1]
    stream = [*_order("41", "BUY MKT", ID, "Submitted"), filled]
    _gateway(monkeypatch, [], short, stream, EMPTY, [DONE, ("102",)], one, still)
    assert _paper(_ready(tmp_path)).place(replace(BUY_IT, quantity=1)).fills == (
        replace(FILL, quantity=1),
    )
