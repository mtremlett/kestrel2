"""An order the broker held and the desk withdrew unfilled is told with the broker's own words
of why it was held first, then the desk's withdrawal, so the reason leads the phone line."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_paper import Said, _account, _but, _gateway, _order
from test_placing import AT, BUY_IT, CHILD, ENDED_42, HELD, ID, MINE, _ready
from test_reports import END, LISTED

from desk import paper, placing


def test_an_order_withdrawn_unfilled_is_told_with_the_brokers_own_words_first(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """21 Dec 2026: VUSA's sale sat accepted and unfilled, and the line he was told led with the
    desk's withdrawal, the broker's reason for holding it last or cut off. The broker's words of
    why it held the order come first, the desk's withdrawal after them, nothing dropped."""
    held_why = ("4", "2", "41", "399", "Order held until the market opens")
    old = _order("7", "SELL STP", "b-stop", "PreSubmitted")
    was, idle = _account([HELD], *old), _account([HELD], *CHILD, *old)
    gone = [_but(MINE[1], 2, "Cancelled")]
    answers: list[Said] = [[CHILD[1], held_why], gone, idle, [("102",)], [END], idle, [ENDED_42]]
    _gateway(monkeypatch, [], was, *answers, silent=True)
    door = paper.Door(paper.DESK)
    report = placing.Paper(LISTED, _ready(tmp_path), lambda: AT, door, lambda: AT).place(BUY_IT)
    reason = str(report.reason)
    first = f"{ID}: the broker said 399: Order held until the market opens"
    assert reason.startswith(first), f"the broker's words are not first: {reason}"
    assert "withdrawn by the desk: not filled at the market" in reason, reason
