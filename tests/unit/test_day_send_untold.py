"""The day's one send refuses, by name, any side's buy that comes without an input a
limit of the gate needs (root-blocker row 789; canon B1)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import book, day_send
from desk.broker import Pretend
from desk.halt import Blocker
from desk.lines import Line
from desk.orders import Order, Settings
from desk.risk import Standing
from desk.store import Bar

MON = date(2025, 11, 10)
A = Line("A", "LSE", "GBP", 1)
NAMED = {
    "held": "where the book stands",
    "pounds": "the pounds each market controls",
    "moves": "the daily moves",
    "traded": "the pounds the line traded",
}  #: each input a limit needs, by its name in the day's own send, and the words that say it
GIVEN: dict[str, Any] = {
    "held": Standing(Decimal(0), Decimal(0), 0),
    "pounds": {},
    "moves": {},
    "traded": Decimal(10**9),
}  #: every one given, and no limit near
AGE = (timedelta(0), timedelta(days=1))  #: how old its price is, given on the order itself


def _sent(root: Path, name: str, *without: str) -> tuple[book.Sent, tuple[str, ...]]:
    """A buy of ten shares by the day's own send, less the inputs left out; what reached the
    broker."""
    root.mkdir()
    fifty, top, low = map(Decimal, (50, 51, 49))
    broker = Pretend({A: (Bar(MON, fifty, top, low, top, 10**7),)}, {})
    broker.open(MON)
    buy = Order(f"20251107-{name}-A", A, 10, fifty, Decimal(1), Decimal(45), session=MON, aged=AGE)
    told = GIVEN | dict.fromkeys(without)
    answer = day_send._send(root, broker, buy, Settings(Decimal(10_000)), None, **told)
    return answer, broker.submitted()


def test_a_buy_of_the_desks_own_without_an_input_a_limit_needs_is_refused_by_name(
    tmp_path: Path,
) -> None:
    assert _sent(tmp_path / "whole", "rsi2")[0].filled == 10, "every input given: it goes"
    for left, name in NAMED.items():
        answer, reached = _sent(tmp_path / left, "rsi2", left)
        assert reached == (), f"a buy sent though the gate was not told {name}: {answer}"
        assert answer.filled == 0 and answer.blocker is Blocker.GATE, answer
        said = answer.reason or ""
        assert "20251107-rsi2-A" in said and [x for x in NAMED.values() if x in said] == [
            name
        ], said
    said = _sent(tmp_path / "none", "rsi2", *NAMED)[0].reason or ""
    assert all(name in said for name in NAMED.values()), f"each one left out is named: {said}"


@pytest.mark.parametrize("name", ["zoo_x", "inc_x"])
def test_a_machinery_buy_that_leaves_two_out_is_refused_naming_both(
    tmp_path: Path, name: str
) -> None:
    answer, reached = _sent(tmp_path / name, name, "pounds", "moves")
    assert reached == () and answer.blocker is Blocker.GATE, answer
    assert str(answer.reason).endswith(f"{NAMED['pounds']}, {NAMED['moves']}"), answer
