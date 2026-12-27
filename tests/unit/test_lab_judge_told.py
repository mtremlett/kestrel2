from datetime import date, timedelta

import numpy as np
import pytest
from numpy.typing import NDArray

from lab import judge_rung_market, judge_strategies, judge_told
from lab.judge_book import Book
from lab.judge_holdings import Holdings
from lab.judge_rung_market import BATCH_MARK, MARKET_MARKS
from lab.worlds import YEAR

DAYS = 40
CLOSES = np.array([[1000 + 10 * (d % 2), 10_000] for d in range(DAYS)], dtype=np.int64)
SHARES = [100 if 5 <= d < 15 or 25 <= d < 35 else 0 for d in range(DAYS)]


def _book(gain: float) -> Book:
    """A planted book: a constant account of 10,000 pounds earning `gain` a day after its own
    costs, in and out of its one line twice, never holding cash shares."""
    return Book(
        equity=(1_000_000,) * DAYS,
        returns=np.full(DAYS, gain),
        held=tuple((s, 0) for s in SHARES),
    )


def _traded(volume: int) -> NDArray[np.int64]:
    """Every day's volume of the line; the cash fund's left unrecorded."""
    return np.array([[volume, 0]] * DAYS, dtype=np.int64)


def test_capacity_is_where_the_edge_after_costs_reaches_zero() -> None:
    """The size told is where the gain after costs is eaten by trades whose cost grows with the
    square root of their share of the day's volume: twice the gain, four times the size; twice
    the volume, twice the size; no gain after costs, no account."""
    base = judge_told.cost_capacity(_book(0.001), CLOSES, _traded(1000))
    assert base is not None and base > 0
    richer = judge_told.cost_capacity(_book(0.002), CLOSES, _traded(1000))
    deeper = judge_told.cost_capacity(_book(0.001), CLOSES, _traded(2000))
    assert richer == pytest.approx(4 * base, rel=1e-9)
    assert deeper == pytest.approx(2 * base, rel=1e-9)
    assert judge_told.cost_capacity(_book(0.0), CLOSES, _traded(1000)) == 0.0
    assert judge_told.cost_capacity(_book(-0.001), CLOSES, _traded(1000)) == 0.0
    assert judge_told.cost_capacity(_book(0.001), CLOSES, _traded(0)) is None


def test_cost_capacity_absolute_and_trade_without_volume() -> None:
    """One value worked by hand: 4 trades of 100 shares at about 10 pounds in a 10,000 pound
    account, 10% of 1000 shares, daily move 1%: (0.001 / (4*0.1*0.01*sqrt(1e-5)/40))**2; a traded
    day with no volume
    recorded is not priced as free."""
    got = judge_told.cost_capacity(_book(0.001), CLOSES, _traded(1000))
    assert got == pytest.approx(1.0e7, rel=0.02)
    gap = _traded(1000)
    gap[5, 0] = 0
    assert judge_told.cost_capacity(_book(0.001), CLOSES, gap) is None


def test_the_market_rungs_left_over_figure_is_told_beside_its_mark() -> None:
    """RB-661: what the market rung read is said beside the answer, with the mark it must clear. A
    rule that holds SPY only in its rising stretches is told a figure above the mark, a fixed mix
    of the same funds one below it, each exactly as the rung reads it."""
    rng = np.random.default_rng(5)
    n = 20 * YEAR
    up = (np.arange(n) // 60) % 2 == 0
    spy = rng.normal(0.0004, 0.01, n) + np.where(up, 0.0008, -0.0008)
    other = rng.normal(0.0003, 0.008, n)
    moves = np.column_stack([spy, other, np.zeros(n)])
    closes = np.rint(1_000_000 * np.exp(np.cumsum(moves, axis=0))).astype(np.int64)
    days = tuple(date(2000, 1, 3) + timedelta(i) for i in range(n))
    mix = np.zeros(closes.shape, dtype=np.int64)
    mix[:, 0], mix[:, 1] = 3000, 6000
    timer = np.zeros(closes.shape, dtype=np.int64)
    timer[up, 0] = 9000
    mark = max(dict(MARKET_MARKS)["left"], BATCH_MARK)
    read, said = {}, {}
    try:
        for name, weights in (("a mix", mix), ("a timer", timer)):
            judge_strategies.register(name, closes, weights, warm=1)
            read[name] = judge_rung_market.left(Holdings(name, closes, days))
            said[name] = judge_told.told(Holdings(name, closes, days), None)
    finally:
        judge_strategies.REGISTERED.clear()
    for name, got in read.items():
        assert got is not None
        assert said[name].market == pytest.approx(got)
        words = f"left after the market {got[0]:.2f} errors against a mark of {mark:.2f}"
        assert words in said[name].words()
    assert read["a timer"][0] > mark > read["a mix"][0]  # type: ignore[index]


def test_a_rule_judged_from_its_printed_day_is_told_its_gain_since_beside_its_gain_before() -> None:
    """RB-1064: a rule judged from its printed day is told its yearly gain over every day after
    it beside every held day before it; one held from its first day is told it has none before."""
    n, cut = 4 * YEAR, 2 * YEAR
    fund = np.where(np.arange(n) < cut, 1.001, 1.0).cumprod() * 100_000
    closes = np.column_stack([np.rint(fund), np.full(n, 10_000)]).astype(np.int64)
    decided = np.zeros(closes.shape, dtype=np.int64)
    decided[:, 0] = 9000
    days = tuple(date(2000, 1, 3) + timedelta(i) for i in range(n))
    whole = judge_strategies.Decided(closes, decided, warm=1, days=days)
    try:
        judge_strategies.register(
            "printed", closes[cut:], decided[cut:], warm=1, days=days[cut:], whole=whole
        )
        since = judge_told.told(Holdings("printed", closes[cut:], days[cut:]), None)
        judge_strategies.register("held from the first", closes, decided, warm=1, days=days)
        alone = judge_told.told(Holdings("held from the first", closes, days), None)
    finally:
        for name in ("printed", "held from the first"):
            judge_strategies.REGISTERED.pop(name, None)
            judge_strategies.REGISTERED.pop(name + judge_strategies.ALL_HISTORY, None)
    assert since.printed is not None and alone.printed is None
    assert since.printed.before > 0.2
    assert since.printed.after == pytest.approx(0.0, abs=1e-2)
    assert "since printed" in since.words() and "since printed" in alone.words()
    assert "no days before" in alone.words()
