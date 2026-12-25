"""Donchian's four-week rule, known answer: on a series built so the published rule fixes the
days, the rule buys and sells on exactly those days, and declares itself as a daily, long-only
rule on every line."""

from __future__ import annotations

import ast
import importlib
from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from decimal import Decimal, localcontext
from pathlib import Path

import pytest

from desk import strategy
from desk.eponymous_bands import EPONYMOUS, DonchianChannelBreakout, DonchianFadeChop
from desk.lines import LINES
from desk.store import Bar
from desk.strategy import ARITHMETIC, Action, Decision, Rule, Timeframe, _run


def decided(name: str, rule: type[Rule], bars: Mapping[str, Sequence[Bar]]) -> tuple[Decision, ...]:
    """The rule's own decisions on every line, as the engine runs it."""
    with localcontext(ARITHMETIC):
        return tuple(d for s, series in bars.items() for d in _run(name, rule(), s, series))


GONE = {
    "desk.eponymous_bollinger_squeeze": ("decide",),
    "desk.eponymous_breakouts": ("decide",),
    "desk.eponymous_clenow_momentum": ("decide",),
    "desk.eponymous_connors": ("decide", "decide_percent_b"),
    "desk.eponymous_connors_three_day_high_low": ("decide",),
    "desk.eponymous_faber_tactical": ("decide",),
    "desk.eponymous_keltner_channel_trend": ("decide",),
    "desk.eponymous_raschke_swing": ("decide",),
    "desk.eponymous_williams_r": ("decide",),
}


def test_no_library_strategy_keeps_a_decision_wrapper_only_tests_call() -> None:
    """Each listed wrapper is gone from its strategy module."""
    left = [
        f"{module}.{name}"
        for module, names in GONE.items()
        for name in names
        if hasattr(importlib.import_module(module), name)
    ]
    assert not left, f"still defined: {left}"


def _bars(closes: list[str]) -> tuple[Bar, ...]:
    out = []
    for n, value in enumerate(closes):
        close = Decimal(str(value))
        day = date(2020, 1, 1) + timedelta(n)
        out.append(Bar(day, close, close + Decimal("0.5"), close - Decimal("0.5"), close, 1000))
    return tuple(out)


def _trades(name: str, closes: list[str]) -> list[tuple[int, Action]]:
    with pytest.MonkeyPatch.context() as only:
        only.setattr(strategy, "STRATEGIES", {name: EPONYMOUS[name]})
        decided = strategy.decide({"X": _bars(closes)})
    return [(n, d.action) for n, d in enumerate(decided) if d.action is not Action.HOLD]


def test_four_week_rule_trades_on_the_days_it_fixes() -> None:
    # 20 flat sessions (highs 100.5, lows 99.5), then: 21 is not a breakout, 22 closes over the
    # 20-day high (101.0 on session 21 is the high; 102 > 101), 24 closes under the 20-day low.
    closes = ["100"] * 20 + ["100.5", "102", "103", "99", "98"]
    assert _trades("donchian_channel_breakout", closes) == [(21, Action.BUY), (23, Action.SELL)]


def test_fade_in_chop_buys_the_low_edge_and_sells_the_midpoint() -> None:
    # 20 flat sessions: channel 99.5-100.5 is a range. 99 closes under its low: buy (20). The
    # channel is now 98.5-100.5, midpoint 99.5: 99.2 is held (21); 100 is over it: sell (22).
    closes = ["100"] * 20 + ["99", "99.2", "100"]
    assert _trades("donchian_fade_chop", closes) == [(20, Action.BUY), (22, Action.SELL)]


def test_fade_in_chop_leaves_a_trend_alone() -> None:
    # A channel 20% wide is no range: the close under its low is not faded.
    closes = [str(100 + n * 2) for n in range(20)] + ["90"]
    assert _trades("donchian_fade_chop", closes) == []


def test_declares_a_daily_rule_on_every_line() -> None:
    for rule in (DonchianChannelBreakout, DonchianFadeChop):
        declared = rule.declared
        assert (declared.bar, declared.universe) == (Timeframe.DAILY, LINES)
    assert DonchianChannelBreakout.declared.hold is None
    assert DonchianFadeChop.declared.hold is None


def test_no_two_money_modules_share_one_function_body() -> None:
    """The money lane's strategy modules hold each function body once (A1.3): a copy, down to
    a two-line `__init__`, is called or inherited instead."""
    seen: dict[str, str] = {}
    for name in ("eponymous_bands", "eponymous_breakouts", "strategy", "intraday"):
        path = Path(__file__).parents[2] / "desk" / f"{name}.py"
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.FunctionDef):
                body = node.body[1:] if ast.get_docstring(node) else node.body
                key = "\n".join(ast.dump(s, annotate_fields=False) for s in body)
                if len(key) > 120:
                    assert key not in seen, f"{name}:{node.name} copies {seen[key]}"
                    seen[key] = f"{name}:{node.name}"
