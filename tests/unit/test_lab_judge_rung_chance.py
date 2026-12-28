"""The chance rung of the new ladder: a market with no edge is refused by it alone."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from lab import judge, judge_rung_chance, judge_strategies
from lab.judge_holdings import Holdings


def test_a_market_with_no_edge_is_refused_by_the_chance_rung_alone_and_the_judge_names_it_nowhere(  # noqa: E501 the card names it
) -> None:
    """The chance rung owns only the planted market with no edge, refuses it on at least 9 seeds
    of 10, is among the door's placed rungs, the door's own check finds every frozen answer right,
    and the judge's own file names that market nowhere, nor a strategy kind of its name."""
    placed = judge_rung_chance.placed()
    rung = placed.rung
    assert rung.name == "chance"
    assert placed.owns == {"none": "chance"}
    assert [w for w, n in judge.OWNER.items() if n == "chance"] == ["none"]
    assert "chance" in [p.rung.name for p in judge.PLACED]
    none = judge_rung_chance.CHANCED["none"]
    assert judge.PLANTED["none"] is none
    refused = sum(not rung.judge(judge.market(s, none), dict(rung.marks)) for s in range(10))
    assert refused >= 9, refused
    assert judge.faults(rung, judge.DOOR_COLUMNS.get("chance")) == []
    assert '"none"' not in Path(judge.__file__).read_text()
    assert "none" not in judge.SHORT_KINDS


def test_a_strategy_is_asked_chance_from_its_first_holding_day(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A strategy holding one line every day bets nothing on the order of days, so its gain no
    shuffle changes is left to the market rung, though it holds nothing on its first day; one that
    holds the line only on its rising days beats its shuffles."""
    rng = np.random.default_rng(3)
    moves = rng.normal(0.0, 0.01, (400, 10))
    closes = np.round(10_000 * np.exp(np.cumsum(moves, axis=0))).astype(np.int64)
    up = np.zeros(closes.shape, dtype=np.int64)
    up[:-2, 2] = (closes[2:, 2] > closes[1:-1, 2]) * 9000  #: held, a day on, through its rises
    every = lambda c: np.where(np.arange(c.shape[1]) == 2, 9000, 0) * np.ones(c.shape, int)  # noqa: E731
    monkeypatch.setattr(judge_strategies, "THE_FOUR", {"every": every, "up": lambda _c: up})
    marks = dict(judge_rung_chance.CHANCE_RUNG.marks)
    assert judge_rung_chance.holdings(Holdings("every", closes, ()), marks)
    assert judge_rung_chance.holdings(Holdings("up", closes, ()), marks)


def test_about_one_market_in_a_hundred_with_no_edge_passes_and_the_edges_still_do() -> None:
    """RB-1062: of 200 no-edge markets, two crashes in each, no more than 1 in 100 and two spreads
    of luck pass (4 at most; shuffled a day at a time, in plain moves, 14 did), and a true edge of a
    yearly Sharpe of 1.0 passes on each of 20. A shuffle keeps runs of days together, loses none,
    and a day's size is read from the days before it alone."""
    rung = judge_rung_chance.CHANCE_RUNG
    marks = dict(rung.marks)
    none, edge = (judge_rung_chance.CHANCED[kind] for kind in ("none", "edge-1.0"))
    passed = [s for s in range(200) if rung.judge(judge.market(s, none), marks)]
    assert len(passed) <= 4, passed
    assert all(rung.judge(judge.market(s, edge), marks) for s in range(20))
    order = judge_rung_chance.shuffled(np.random.default_rng(1), 1000)
    assert sorted(order) == list(range(1000))
    together = np.count_nonzero(np.diff(order) == 1)
    assert together >= 1000 - 2 * (1000 // judge_rung_chance.RUN + 2)
    moves = np.random.default_rng(2).normal(0, 0.01, (3, 100))
    later = moves.copy()
    later[:, 60:] *= 9
    same = judge_rung_chance.swings(moves)[:61] == judge_rung_chance.swings(later)[:61]
    assert same.all() and judge_rung_chance.swings(later)[70] > judge_rung_chance.swings(moves)[70]
