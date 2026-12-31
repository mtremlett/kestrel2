"""A part-filled buy whose cancel gets no answer is still stopped for what it got."""

from collections.abc import Sequence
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

from desk.book import Reach, reach
from desk.broker import Disconnected

UNREAD = _account([_but(HELD, 14, "ten")])  #: an account whose shares cannot be read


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


@pytest.mark.parametrize(
    ("settling", "kind", "how_far"),
    [
        (_account([], *_order("41", "BUY MKT", ID, "Submitted", 16)), Disconnected, Reach.ORDER),
        ([], TimeoutError, Reach.DESK),
        (UNREAD, ValueError, Reach.DESK),
    ],
    ids=["still working", "unanswered", "unreadable"],
)
def test_a_part_whose_stop_fails_too_is_said_and_the_failure_reaches_as_far_as_it_did(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    settling: Sequence[Sequence[str]],
    kind: type[Exception],
    how_far: Reach,
) -> None:
    _gateway(monkeypatch, [], EMPTY, [CHILD[1]], [], settling, UNREAD, silent=True)
    with pytest.raises(kind, match="the stop for the shares filled is not settled") as raised:
        _paper(_ready(tmp_path)).place(BUY_IT)
    assert reach(raised.value, sent=True) is how_far
