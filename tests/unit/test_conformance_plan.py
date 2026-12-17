"""The conformance plan's sizing, split from test_conformance.py (size cap)."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from test_conformance import FRI, FX, HOME, ID, ISF, MON, SPY, STAMP, VUAG, _fetch, _plan, _store

from desk import conformance
from desk.command import CAPITAL
from desk.orders import Order, Sale
from desk.strategy import Action, Decision


def test_the_runs_orders_are_on_the_line_that_traded_most_sized_by_the_desk_dated_the_day_before(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = _plan(monkeypatch)
    assert run.first == Order(ID.format(1), VUAG, 1, Decimal(110), Decimal(1), Decimal(99))
    assert run.sale == Sale(ID.format(2), VUAG, 1)
    # the desk's size at 110: the most whole shares inside a fifth of its capital, any capital
    shares = run.second.quantity
    assert shares > 1 and 110 * shares <= CAPITAL / 5 < 110 * (shares + 1)
    assert run.second == Order(ID.format(3), VUAG, shares, Decimal(110), Decimal(1), Decimal(99))
    assert run.refusal == Decision("conf0lse1005", "SPY", FRI, Action.BUY)
    with pytest.raises(ValueError, match="no plain line"):
        conformance.plan([], SPY, MON.date(), FX, STAMP, HOME)
    with pytest.raises(ValueError, match="VUAG: the store has no bar of 2026-11-16"):
        conformance.plan([VUAG], SPY, MON.date() + timedelta(days=1), FX, STAMP, HOME)


def test_one_line_without_a_bar_is_left_out_of_the_plan(monkeypatch: pytest.MonkeyPatch) -> None:
    run = _plan(monkeypatch)
    _store(monkeypatch, lambda line, day: () if line is ISF else _fetch(line, day))
    assert conformance.plan([ISF, VUAG], SPY, MON.date(), FX, STAMP, HOME).first == run.first
