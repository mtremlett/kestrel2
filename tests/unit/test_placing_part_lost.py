"""A part-filled buy is left under its stop whatever fails after it is sent."""

from pathlib import Path

import pytest
from test_paper import _account, _but, _gateway, _order
from test_placing import (
    AT_STOP,
    BUY_IT,
    CHILD,
    EMPTY,
    ENDED_42,
    HELD,
    ID,
    MINE,
    RESTS,
    _msg,
    _paper,
    _ready,
)

BOUGHT_SOME = _order("41", "BUY MKT", ID, "Submitted", 16)
PART = _account([_but(HELD, 14, "10")], *CHILD, *BOUGHT_SOME)
CANCELLED = [_but(MINE[1], 2, "Cancelled")]


def test_a_part_filled_buy_is_stopped_whatever_fails_after_it_is_sent(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    broker = _paper(_ready(tmp_path))
    ten = _msg(AT_STOP | {17: "10"})
    # the link drops while the order is waited for
    sent = _gateway(monkeypatch, [], EMPTY, [CHILD[1]], PART, RESTS, [ENDED_42])
    with pytest.raises(OSError):
        broker.place(BUY_IT)
    assert ten in sent, "the link dropped: no stop was sent for the ten shares filled"
    # the cancel is answered, then the reading of what happened gets nothing
    sent = _gateway(
        monkeypatch, [], EMPTY, [CHILD[1]], CANCELLED, [], PART, RESTS, [ENDED_42], silent=True
    )
    with pytest.raises(OSError):
        broker.place(BUY_IT)
    assert ten in sent, "the reading went unanswered: no stop was sent for the ten shares filled"
