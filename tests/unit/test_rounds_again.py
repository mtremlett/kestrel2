"""The round owed once more (R-RUNNER-395): only orders the desk itself cancelled go again."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_day_standing import BARS, ROOM, TUE, A, _In
from test_running import MON

from desk import book, day, halt, paper, rounds, running_notes, strategy, venues
from desk.broker import Pretend
from desk.halt import Blocker
from desk.lines import LINES

LSE = [line.symbol for line in LINES if line.venue == "LSE"][:3]
TODAY = MON.date()


def _plant(root: Path, cancelled: list[str], noted: tuple[str, ...] = ("orders LSE",)) -> None:
    book._write(
        root / book.CANCELS, [[f"{TODAY:%Y%m%d}-s-{s}", TODAY.isoformat()] for s in cancelled]
    )
    for what in noted:
        running_notes._note(root, MON, what, "x")


def test_only_the_desks_own_cancels_go_again_once_and_not_after_the_close(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    look, open_ = SimpleNamespace(), venues.hours("LSE", TODAY).open
    assert rounds._again(tmp_path, open_, look) == {}  # type: ignore[arg-type]  # no cancels
    _plant(tmp_path, LSE[:2])  # a third order was refused or cancelled by the broker: not listed
    now = open_ + timedelta(minutes=30)
    assert rounds._again(tmp_path, now, look) == {"LSE": set(LSE[:2])}  # type: ignore[arg-type]
    assert rounds._again(tmp_path, now, None) == {}  # the look failed
    fill = SimpleNamespace(order_id=f"{TODAY:%Y%m%d}-s-{LSE[0]}-r1", day=TODAY)
    monkeypatch.setattr(book, "fills", lambda _root: [fill])  # one went again and filled
    assert rounds._again(tmp_path, now, look) == {"LSE": {LSE[1]}}  # type: ignore[arg-type]
    after = venues.hours("LSE", TODAY).close + timedelta(minutes=1)
    assert rounds._again(tmp_path, after, look) == {}  # type: ignore[arg-type]
    running_notes._note(tmp_path, now, "orders LSE again", "x")
    assert rounds._again(tmp_path, now, look) == {}  # type: ignore[arg-type]  # never a third


def test_orders_the_round_cap_carried_go_again_once_a_sale_with_a_buy(tmp_path: Path) -> None:
    """R-RUNNER-473: the morning's CARRIED ids, a sale and a buy, are sent at the next step."""
    look, now = SimpleNamespace(), venues.hours("LSE", TODAY).open + timedelta(minutes=30)
    _plant(tmp_path, [])
    carried = [halt.Blocked(f"{TODAY:%Y%m%d}-s-{s}", halt.Blocker.CARRIED, 0, "x") for s in LSE[:2]]
    halt.note(tmp_path, TODAY, carried)
    assert rounds._again(tmp_path, now, look) == {"LSE": set(LSE[:2])}  # type: ignore[arg-type]
    running_notes._note(tmp_path, now, "orders LSE again", "x")
    assert rounds._again(tmp_path, now, look) == {}  # type: ignore[arg-type]  # neither twice


def test_a_round_handed_a_full_step_list_sends_nothing_and_carries_its_orders(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """THE STEP'S ONE CAP (R-RUNNER-576): a round handed the step's list holding MAX_ORDERS sends
    nothing and carries its orders; unhanded, it keeps its own list and sends."""
    monkeypatch.setattr(strategy, "STRATEGIES", {"desk_in": _In})
    rates, broker = {"GBP": Decimal(1)}, Pretend(BARS, {})
    broker.open(TUE)
    spent = [book.Sent(f"s-{n}", 1, None, None) for n in range(paper.MAX_ORDERS)]
    args = (tmp_path, {A: BARS[A][:1]}, broker, ROOM, TUE, rates)
    (answer,) = day.trade(*args, step=spent)
    assert (answer.filled, answer.blocker) == (0, Blocker.CARRIED) and not broker.submitted()
    assert len(spent) == paper.MAX_ORDERS + 1, "the step's list grew by the round's answer"
    (sent,) = day.trade(tmp_path / "own", *args[1:])
    assert sent.filled > 0 and len(broker.submitted()) == 1
