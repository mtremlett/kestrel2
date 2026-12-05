"""Contract of lab/feasibility.py: the count of passed rules and the percent-a-day number."""

from decimal import Decimal

import pytest

from desk.command import CAPITAL
from lab import feasibility
from lab.feasibility import Earned


def row(rule: str, line: str = "VUKE", passed: bool = True) -> dict[str, object]:
    return {
        "cell": [rule, line],
        "answer": "PASS" if passed else "FAIL",
        "every": passed,
        "unrun": {},
    }


def test_the_agate_is_judged_in_percent_of_the_capital() -> None:
    rows = [row("a"), row("a", "SPY"), row("b"), row("c"), row("d", passed=False)]
    assert Decimal(100) / CAPITAL * 100 == feasibility.TARGET  # read: 0.0427% on 234,000
    at = [Earned("a", CAPITAL * Decimal("0.0005") * 30, 30, CAPITAL)]  # 0.05% a day
    result = feasibility.measure(rows, at)
    assert (result.passed, result.per_day) == (("a", "b", "c"), Decimal("0.05"))
    assert result.feasible
    half = Earned("a", CAPITAL * Decimal("0.0005") * 15, 30, CAPITAL / 2)  # follows capital
    assert half.per_day == Decimal("0.05")
    short = feasibility.measure([row("a")], [Earned("a", CAPITAL * Decimal("0.0004"), 1, CAPITAL)])
    asked = f"0.0400% a day, {feasibility.TARGET:.4f}% asked"  # 0.0427% on 234,000
    assert short.short == ("1 rules passed, 3 asked", asked)


def test_a_rule_with_a_rung_unrun_is_not_passed() -> None:
    open_rung = row("a") | {"unrun": {"regimes": "no weather"}}
    assert feasibility.passed_rules([open_rung]) == ()


def test_records_must_match_passed_rules_once_each() -> None:
    with pytest.raises(ValueError, match="not passed: z"):
        feasibility.measure([row("a")], [Earned("z", Decimal(1), 1, CAPITAL)])
    with pytest.raises(ValueError, match="two records"):
        feasibility.measure([row("a")], [Earned("a", Decimal(1), 1, CAPITAL)] * 2)
    with pytest.raises(ValueError, match="days"):
        Earned("a", Decimal(1), 0, CAPITAL)
    with pytest.raises(ValueError, match="capital"):
        Earned("a", Decimal(1), 1, Decimal(0))
