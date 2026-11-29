"""placing: a resting stop moved at the paper broker, through the same fake gateway."""

from __future__ import annotations

from decimal import Decimal

import pytest
from test_paper import _account, _gateway, _order, _wire
from test_placing import (
    ACCOUNT,
    AT_STOP,
    BARE,
    CANCEL_7,
    ENDED_7,
    HELD,
    ID,
    RESTS,
    _msg,
    _paper,
)

from desk import conformance, history, live, paper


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
