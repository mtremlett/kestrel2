"""The span rung of the new ladder (root-blocker row 279)."""

from __future__ import annotations

import importlib
from collections.abc import Iterator
from datetime import date

import numpy as np
import pytest

from desk import venues
from lab import history_bars, judge, judge_results, judge_rung_span, judge_strategies
from lab.judge_holdings import Holdings

SPAN_OWNS = ("short", "late", "holed", "one-hole")


def test_a_market_every_line_of_which_lacks_its_last_first_or_a_middle_session_is_refused_by_the_span_rung_alone(  # noqa: E501 - the check is named by the card
) -> None:
    """The span rung owns exactly the short, late and holed markets, and the one with a hole in one
    line alone, refuses each on five seeds of five, passes a true edge on five of five, is
    placed, and its answers are right."""
    span = importlib.import_module("lab.judge_rung_span")
    got = span.placed()
    assert got.owns == dict.fromkeys(SPAN_OWNS, "span")
    marks = dict(got.rung.marks)
    for world in SPAN_OWNS:
        said = [
            got.rung.judge(judge.lived((got.rung.asked or {})[world], s), marks) for s in range(5)
        ]
        assert not any(said), world
    edge = [got.rung.judge(judge.market(s, judge.PLANTED["edge-1.0"]), marks) for s in range(5)]
    assert all(edge)
    assert got.rung.name in {p.rung.name for p in judge.PLACED}
    assert judge.faults(got.rung, (got.rung.marks, got.answers)) == []


@pytest.fixture(autouse=True)
def _forgets() -> Iterator[None]:
    """No made-up rule outlives its test."""
    yield
    judge_strategies.REGISTERED.clear()


def _asked(days: tuple[date, ...], hole: tuple[int, int] | None = None) -> tuple[bool, float]:
    """The rung's answer, and the figure kept beside it, for a rule that holds fund 1 from its 50th
    day, beside fund 0 and cash; `hole` is a day and a fund with no price."""
    closes = np.full((len(days), 3), 10_000, dtype=np.int64)
    asked = np.zeros(closes.shape, dtype=np.int64)
    asked[49:, 1] = 9_000
    judge_strategies.register("ruled", closes, asked, days=days)
    given = closes.copy()
    if hole is not None:
        given[hole] = 0
        judge_strategies.REGISTERED["ruled"] = judge_strategies.Decided(given, asked, days=days)
    h, marks = Holdings("ruled", given, days), {"lacked": 0.0}
    return judge_rung_span.holdings(h, marks), judge_results.RUNG_FIGURES["span"](h, marks)[0] or 0


def test_one_held_funds_hole_and_a_history_that_stops_before_it_is_due_are_refused() -> None:
    """RB-1056: whole to the day due, a rule passes. One day without a price in the fund it holds,
    beside priced ones, is refused; so is every fund stopping five sessions early, and a session of
    New York's that every fund lacks. A hole in a fund it never holds, or in its own before it holds
    it, is no fault of the rule's."""
    days = venues.sessions("US", date(2024, 1, 2), history_bars.SEALED_TO)
    assert _asked(days) == (True, 0)
    assert _asked(days, (200, 1)) == (False, 1)
    assert _asked(days, (200, 0)) == (True, 0) and _asked(days, (20, 1)) == (True, 0)
    assert _asked(days[:-5]) == (False, 5)
    assert _asked(days[:100] + days[101:]) == (False, 1)
