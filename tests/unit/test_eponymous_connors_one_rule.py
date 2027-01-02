"""Connors' two-day RSI rule is worked out once, in desk.strategy; the library sets its numbers."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import eponymous_connors
from desk.eponymous_connors import ConnorsRsi2
from desk.store import Bar
from desk.strategy import Rule, _Rsi2

#: 200 days up by 1, then a fall of 10: a 2-day RSI of 9.09, over the trend; a rise sells it
CLOSES = [*range(100, 300), 289, 290, 300]


def _held(rule: Rule) -> list[int]:
    """The days, by number, that the rule is in the market after the close."""
    days, holding = [], False
    for n, close in enumerate(map(Decimal, CLOSES)):
        bar = Bar(date(2020, 1, 1) + timedelta(days=n), close, close, close, close, 1)
        holding = rule.step(bar, holding)
        days += [n] * holding
    return days


def test_the_librarys_dip_rule_is_the_desks_own_at_its_own_number(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert _held(ConnorsRsi2()) == [200, 201]  # 9.09 is under the library's 10
    assert _held(_Rsi2()) == []  # and not under the desk's own 5
    monkeypatch.setattr(_Rsi2, "step", lambda *_: False)
    assert _held(ConnorsRsi2()) == []  # one working out: stopped there, it is stopped here
    lines = Path(eponymous_connors.__file__).read_text(encoding="utf-8").splitlines()
    assert len(lines) <= 94  # 112 while it was written out twice
