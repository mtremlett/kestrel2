"""The order test proves a cancel by rule, never by a seed's chance (RB-1115)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from test_conformance import EQQQ, FX, HOME, ISF, SPY, STAMP, _store

from desk import conformance_parts as parts
from desk import venues
from desk.lines import Line
from desk.store import Bar


def _fetch(line: Line, before: date) -> tuple[Bar, ...]:
    last = venues.sessions(line.venue, before - timedelta(days=10), before - timedelta(days=1))[-1]
    return (Bar(last, *(Decimal(50),) * 4, 1000),)


def test_within_five_sessions_the_unseeded_order_test_sends_a_limit_it_then_cancels(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _store(monkeypatch, _fetch)
    days = venues.sessions(EQQQ.venue, date(2027, 1, 11), date(2027, 1, 15))
    runs = [parts.plan([EQQQ, ISF], SPY, day, FX, STAMP, HOME) for day in days]

    assert len(runs) == 5
    assert any(run.rest is not None and 4 in run.draw for run in runs)
