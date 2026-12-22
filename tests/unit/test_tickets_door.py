"""A judged strategy's ticket at the paper account's own door: its port, and the day's check."""

from __future__ import annotations

import json
import socket
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

import pytest
from test_paper import _account, _but, _gateway, _order
from test_placing import ACCOUNT, AT, DATED, EMPTY, ENDED, FILLS, HELD, _paper, _ready
from test_reports import BOUGHT, DONE, END, IITU

from desk import book, tickets
from desk.command import PREFLIGHTS
from desk.halt import Blocker
from desk.orders import Settings
from desk.store import Bar

ANSWER = {"strategy": "ema_cross", "verdict": "passed"}
NONE = [("102",)]  #: no order of the day has ended
#: the reads before a send: what the broker did with the id, then the book against the account
READ: list[Sequence[Sequence[str]]] = [EMPTY, NONE, [END], [END], EMPTY, EMPTY]
QUESTIONS = (ACCOUNT, ENDED, FILLS)  #: none of them an order
ID = "20261113-inc_board ema_cross-IITU"


def _root(tmp_path: Path) -> Path:
    (tmp_path / "desk").mkdir()
    return tmp_path / "desk"


def _round(root: Path) -> book.Sent:
    """Monday 16 November's round of one ticket, on Friday's close, at the real paper door."""
    data = root.parent / tickets.BOARD_KEPT
    data.parent.mkdir(exist_ok=True)
    data.write_text(json.dumps(ANSWER) + "\n", encoding="utf-8")
    (root / PREFLIGHTS).write_text(f"PREFLIGHT {AT:%a %d %b}: READY. all.\n", encoding="utf-8")
    row = {"strategy": "ema_cross", "tier": "passed", "symbols": ["IITU"], "answer": ANSWER}
    row["judged"] = tickets.DOLLARS
    words = json.dumps({"day": DATED.isoformat(), "tickets": [row]})
    (root / tickets.TICKETS_ON).write_text(words, encoding="utf-8")
    price, sent = Decimal("37.55"), list[book.Sent]()
    bars = {IITU: [Bar(DATED, *(price,) * 4, 10**6)]}
    board = tickets.handed(root), Settings(Decimal(234_000)), None
    told, rates = (AT.date(), None), {"GBP": Decimal(1)}
    tickets.trade(root, _paper(root), told, {"IITU": IITU}, bars, rates, sent, board)
    (one,) = sent
    assert one.order_id == ID
    return one


def _one(message: Sequence[str]) -> list[str]:
    """The gateway's word of the plan's 26 shares bought on Friday, as of one share today by ID."""
    swaps = {"26": "1", "20261113-rsi2-IITU": ID, "Filled Size: 26": "Filled Size: 1"}
    return [swaps.get(x, x).replace("20261113 ", "20261116 ") for x in message]


def test_a_ticket_reaches_the_paper_account_whole_as_one_share_under_its_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _ready(_root(tmp_path))
    stop, rests = _order("42", "SELL STP 3379.0", f"{ID}-stop", "PreSubmitted", 1)
    child = _but(stop, 14, "1"), rests
    filling = [*_order("41", "BUY MKT", ID, "Submitted", 1), *child]
    filling.append(_order("41", "BUY MKT", ID, "Filled", 0)[1])
    under, fill = _account([_but(HELD, 14, "1")], *child), [_one(BOUGHT), END]
    did = [[_one(DONE), ("102",)], fill]
    sent = _gateway(monkeypatch, *READ, [], EMPTY, filling, under, *did, under, fill)
    one = _round(root)
    assert (one.filled, one.blocker, one.reason) == (1, None, None)
    assert [(f.order_id, f.quantity) for f in book.fills(root)] == [(ID, 1)]
    (order,) = (asked for asked in sent if asked and asked not in QUESTIONS)
    assert b"\0BUY\x001\0MKT\0" in order and b"\0SELL\x001\0STP\0" in order


def test_no_ticket_goes_before_the_days_check_of_the_account(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """desk.clearance, asked at the door by every order: the account read, and nothing sent."""
    root = _ready(_root(tmp_path))
    (root / "checks.csv").unlink()
    sent = _gateway(monkeypatch, *READ)
    one = _round(root)
    assert (one.filled, one.blocker) == (0, Blocker.BROKER)
    assert "the paper account has not been checked today" in str(one.reason)
    assert len(sent) == len(READ) and all(asked in QUESTIONS for asked in sent)


def test_a_tickets_round_dials_the_paper_port_and_no_other(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dialled = list[object]()

    def refuse(address: object, **_: object) -> None:
        dialled.append(address)
        raise ConnectionRefusedError("nothing is dialled in a test")

    monkeypatch.setattr(socket, "create_connection", refuse)
    with pytest.raises(ConnectionRefusedError):
        _round(_ready(_root(tmp_path)))
    assert dialled == [("127.0.0.1", 4002)]
