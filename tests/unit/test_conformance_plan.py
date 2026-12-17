"""The conformance plan's sizing, split from test_conformance.py (size cap)."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_conformance import FRI, FX, HOME, ID, ISF, MON, SPY, STAMP, VUAG, _fetch, _plan, _store

from desk import conformance
from desk import conformance_parts as parts
from desk.broker import Pretend
from desk.command import CAPITAL
from desk.orders import Order, Sale
from desk.store import Bar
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


def test_a_limit_cancelled_between_a_buy_and_its_sale_leaves_the_buys_stop_resting(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _store(monkeypatch, _fetch)
    run = next(
        r
        for s in range(40)
        if (r := conformance.plan([ISF, VUAG], SPY, MON.date(), FX, STAMP, HOME, s)).rest
    )
    at = Decimal(110 if run.first.line is VUAG else 10)
    broker = Pretend({run.first.line: (Bar(run.today, *(at,) * 4, 0),) * 2}, {})
    broker.open(run.today)
    side = conformance.Side(tmp_path, broker, lambda: (), lambda _: None)
    parts._send(side, run.first)
    assert parts._limit(side, run).endswith("cancelled and seen gone")
    assert broker.stops() == ((run.first.line.symbol, 1),)


def test_a_limit_the_real_door_withdrew_itself_is_seen_gone_and_any_other_cancel_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _store(monkeypatch, _fetch)
    run = next(
        r
        for s in range(40)
        if (r := conformance.plan([ISF, VUAG], SPY, MON.date(), FX, STAMP, HOME, s)).rest
    )
    at = Decimal(110 if run.first.line is VUAG else 10)
    broker = Pretend({run.first.line: (Bar(run.today, *(at,) * 4, 0),) * 2}, {})
    broker.open(run.today)
    side = conformance.Side(tmp_path, broker, lambda: (), lambda _: None)
    monkeypatch.setattr(
        parts, "_send", lambda *_: "x: 0 of 1 shares done (x: withdrawn by the desk)"
    )
    assert parts._limit(side, run).endswith("cancelled and seen gone")  # nothing left to cancel
    monkeypatch.setattr(parts, "_send", lambda *_: "x: 0 of 1 shares done")
    with pytest.raises(ValueError, match="the limit alone was due"):
        parts._limit(side, run)
