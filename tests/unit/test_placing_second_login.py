"""No buy leaves the desk while the broker refuses prices for a second login."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_paper import _account, _gateway
from test_placing import AT, BUY_IT, CHILD, EMPTY, FILLING, HELD, _msg, _ready
from test_reports import BOUGHT, DONE, END, LISTED

from desk import paper, placing
from desk.lines import Line
from desk.orders import Refused

SECOND = [
    "4",
    "2",
    "1",
    "162",
    "Historical Market Data Service error message:Trading TWS session is connected from a "
    "different IP address",
]
ANSWERED = [paper.BARS, "1", "", "", "0"]
BUYING = _msg({16: "BUY", 27: "0"})


def test_no_buy_is_sent_while_a_price_is_refused_for_a_second_login(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    door = paper.Door(paper.DESK)
    broker = placing.Paper(LISTED, _ready(tmp_path), lambda: AT, door)
    line = Line("IITU", "LSE", "GBP", 1)

    def price() -> None:
        paper.bars(line, "212969319", "LSEETF", "1 min", 60, tuple, door)

    did, under = [[DONE, ("102",)], [BOUGHT, END]], _account([HELD], *CHILD)
    sent = _gateway(monkeypatch, [SECOND])
    with pytest.raises(paper.SecondLogin, match="162"):
        price()
    sent = _gateway(monkeypatch, [], EMPTY, FILLING, under, *did, under)
    with pytest.raises(Refused, match="different IP"):
        broker.place(BUY_IT)
    assert not [m for m in sent if BUYING in m], "a buy went while another login held it"
    _gateway(monkeypatch, [ANSWERED])
    price()
    sent = _gateway(monkeypatch, [], EMPTY, FILLING, under, *did, under)
    broker.place(BUY_IT)
    assert [m for m in sent if BUYING in m], "no buy once the login was back"
