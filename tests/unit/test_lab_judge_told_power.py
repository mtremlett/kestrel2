"""RB-1270: every answer says how often a true edge would be seen over the years it judged."""

from __future__ import annotations

from datetime import date

import numpy as np
import pytest

from desk import venues
from lab import judge_strategies, judge_told
from lab.judge_holdings import Holdings

LAST = date(2025, 11, 13)


def _words(name: str, first: date) -> str:
    """What is told beside the answer of a made-up rule, in its fund every other ten days."""
    days = venues.sessions("US", first, LAST)
    draws = np.random.default_rng(5).normal(0.0002, 0.01, len(days))
    fund = 10_000 * np.exp(np.cumsum(draws))
    cash = 8_000 * np.exp(np.arange(len(days)) * 0.00005)
    closes = np.column_stack([fund, cash]).round().astype(np.int64)
    held = (np.arange(len(days)) // 10 % 2 * 10_000).astype(np.int64)
    decided = np.column_stack([held, np.zeros_like(held)])
    judge_strategies.register(name, closes, decided, same_close=False, days=days)
    return judge_told.told(Holdings(name, closes, days), None).words()


@pytest.mark.parametrize(
    ("first", "said"),
    [
        (date(2000, 11, 13), "16, 69 and 98 in 100 over its 25.0 years"),
        (date(2006, 11, 13), "10, 52 and 91 in 100 over its 19.0 years"),
        (date(2013, 11, 13), "5, 28 and 68 in 100 over its 12.0 years"),
    ],
)
def test_every_answer_says_how_often_a_true_edge_would_be_seen_over_its_own_years(
    first: date, said: str
) -> None:
    """The chance that an edge's own figure, its yearly Sharpe times the root of the years, clears
    the real-money mark of three: the most it can be, for the other rungs are still to pass."""
    told = _words(f"made-up rule from {first}", first)
    assert f"a true edge of yearly Sharpe 0.4, 0.7 or 1.0 is seen at best {said}" in told


def test_a_book_given_no_days_is_told_of_no_years() -> None:
    assert "true edge" not in judge_told.Told(None, None, ()).words()
