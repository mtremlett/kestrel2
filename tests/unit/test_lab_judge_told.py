import numpy as np
import pytest
from numpy.typing import NDArray

from lab import judge_told
from lab.judge_book import Book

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
