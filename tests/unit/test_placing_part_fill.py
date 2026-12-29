"""A part-filled buy whose rest the broker will not cancel is still stopped for what it got."""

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
    MINE,
    RESTS,
    UNFOUND,
    _msg,
    _paper,
    _ready,
)

from desk import placing

BOUGHT_SOME = _order("41", "BUY MKT", ID, "Submitted", 16)  # the rest of the buy, still working
PART = _account([_but(HELD, 14, "10")], *CHILD, *BOUGHT_SOME)


def test_a_part_filled_buy_whose_cancel_is_refused_is_left_under_a_stop_for_the_shares_filled(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    broker = _paper(_ready(tmp_path))
    sent = _gateway(
        monkeypatch, [], EMPTY, [CHILD[1]], [UNFOUND], PART, PART, RESTS, [ENDED_42], silent=True
    )
    with pytest.raises(placing.NotCancelled):
        broker.place(BUY_IT)
    ten = _msg(AT_STOP | {17: "10"})
    assert ten in sent, "ten shares filled and no stop was sent for them"
    assert sent[sent.index(ten) + 1 :] == [CANCEL_42]


def test_a_refused_cancel_is_raised_when_no_long_shares_came_or_the_part_stop_is_ended(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    broker = _paper(_ready(tmp_path))
    for was, held in (("0", "0"), ("-10", "-5")):  # nothing filled; a short bought back in part
        first = _account([_but(HELD, 14, was)])
        after = _account([_but(HELD, 14, held)], *CHILD, *BOUGHT_SOME)
        sent = _gateway(monkeypatch, [], first, [CHILD[1]], [UNFOUND], after, after, silent=True)
        with pytest.raises(placing.NotCancelled):
            broker.place(BUY_IT)
        assert len(sent) == 6, f"{held} held: a stop was sent or the buy's own cancelled"
    ended = [_but(MINE[1], 2, "Cancelled")]
    _gateway(monkeypatch, [], EMPTY, [CHILD[1]], [UNFOUND], PART, PART, ended, silent=True)
    with pytest.raises(placing.NotCancelled, match="the shares filled is not settled") as caught:
        broker.place(BUY_IT)
    assert caught.value.refused == (ID,)
