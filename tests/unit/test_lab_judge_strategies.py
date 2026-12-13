"""The four trend strategies (docs/PLAN.md, PLUMB 11a), against holdings worked by hand."""

from __future__ import annotations

import numpy as np
import pytest

from lab import judge_book
from lab import judge_strategies as js

DAYS = 330
FULL = judge_book.FULL


def _closes(seed: int = 3) -> js.Grid:
    """Seeded random walks in whole pence, ten kinds."""
    steps = np.random.default_rng(seed).normal(0.0004, 0.01, (DAYS, js.KINDS))
    return np.asarray(np.round(10_000 * np.exp(np.cumsum(steps, axis=0))), dtype=np.int64)


def _by_hand(name: str, c: js.Grid, t: int) -> list[int]:
    """What `name` decides at close `t`, worked in plain lists from its source's rule."""
    row, risky = [0] * js.KINDS, range(js.RISKY)
    if name == "trend blend":
        for a in risky:
            looks = sum(t >= lag and c[t][a] > c[t - lag][a] for lag in (21, 63, 252))
            row[a] = looks * FULL // 27
    elif name == "dual momentum" and t >= 252:
        g = [c[t][a] / c[t - 252][a] for a in range(js.KINDS)]
        best = 0 if g[0] >= g[1] else 1
        row[best] = FULL if g[0] > g[9] else 0
    elif name == "asset-class ranking" and t >= 252:
        score = {a: sum(c[t][a] / c[t - lag][a] for lag in (63, 126, 252)) for a in risky}
        for a in sorted(risky, key=lambda a: (-score[a], a))[:3]:
            row[a] = FULL // 3
    elif name == "ten-month average" and t >= 209:
        for a in risky:
            row[a] = FULL // 9 if c[t][a] * 210 > sum(int(x) for x in c[t - 209 : t + 1, a]) else 0
    return row


@pytest.mark.parametrize("name", list(js.THE_FOUR))
def test_each_trend_strategy_holds_what_its_published_rule_says(name: str) -> None:
    """PF71: each rule's own indicator and setting, checked day by day against a plain worked
    case; and held up to a day moves when later days are added, whole account never passed."""
    c = _closes()
    got = js.held(name, c)
    assert [list(got[t + 1]) for t in range(DAYS - 1)] == [
        _by_hand(name, c, t) for t in range(DAYS - 1)
    ]
    assert got.any() and (got >= 0).all() and (got.sum(axis=1) <= FULL).all() and not got[0].any()
    judge_book.run(c, got, 1_000_000, judge_book.Costs())  # the account can hold it, never over
    cut = 300
    assert (js.held(name, c[:cut]) == got[:cut]).all()


@pytest.mark.parametrize("name", list(js.THE_FOUR))
def test_a_days_own_close_never_reaches_its_own_holding(name: str) -> None:
    """PF72: a day opens away from its close, so changing a close moves tomorrow, not today."""
    c = _closes()
    other = c.copy()
    other[310] = other[310] * 3 + 7
    moved = np.flatnonzero((js.held(name, c) != js.held(name, other)).any(axis=1))
    assert moved.size == 0 or moved.min() > 310


def test_a_rule_is_fed_whole_pence_of_the_ten_kinds_and_nothing_else() -> None:
    """PF70: a float price, a missing kind or a zero price is refused by name, never read."""
    c = _closes()
    bads: list[js.Grid] = [c.astype(np.float64), c[:, :9], np.zeros_like(c)]
    for bad in bads:
        with pytest.raises(ValueError, match="whole pence"):
            js.held("trend blend", bad)
