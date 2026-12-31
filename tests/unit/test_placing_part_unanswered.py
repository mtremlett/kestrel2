"""A part-filled buy whose cancel gets no answer is still stopped for what it got."""

from pathlib import Path

import pytest
from test_paper import _account, _but, _gateway, _order
from test_placing import (
    AT_STOP,
    BUY_IT,
    CANCEL_42,
    CHILD,
    EMPTY,
    ENDED_42,
    HELD,
    ID,
    RESTS,
    _msg,
    _paper,
    _ready,
)

from desk.broker import Disconnected


def test_a_part_filled_buy_whose_cancel_gets_no_answer_is_left_under_a_stop_for_the_shares_filled(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    working = _order("41", "BUY MKT", ID, "Submitted", 16)
    part = _account([_but(HELD, 14, "10")], *CHILD, *working)
    broker = _paper(_ready(tmp_path))
    sent = _gateway(
        monkeypatch, [], EMPTY, [CHILD[1]], [], part, part, RESTS, [ENDED_42], silent=True
    )
    with pytest.raises(Disconnected):
        broker.place(BUY_IT)
    ten = _msg(AT_STOP | {17: "10"})
    assert ten in sent, "ten shares filled and no stop was sent for them"
    assert sent[sent.index(ten) + 1 :] == [CANCEL_42]
