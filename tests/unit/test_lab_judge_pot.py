"""The whole pot judged once: a named set of books read as one, its three answers (RB-1012)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from lab import judge_book, judge_pot

DAYS, EARLY = 5040, 2520  #: twenty years of days, the first ten to weigh by
EDGE = 0.0003  #: each strong book's mean day: a yearly Sharpe near 0.5 alone, under 2 as a pot


def _books(drift: float, size: float, seed: int) -> list[judge_book.Book]:
    rng = np.random.default_rng(seed)
    return [judge_book.Book((), rng.normal(drift, 0.01, DAYS) * size) for _ in range(6)]


def test_books_of_no_edge_fail_the_pot_and_planted_strong_independent_ones_pass(
    tmp_path: Path,
) -> None:
    """Books of no edge fail; strong independent ones pass all three answers; the same strong
    ones at eight times the size keep their luck and their gain but fail on the fall."""
    market = np.random.default_rng(3).normal(0.0002, 0.01, DAYS)
    cash = np.zeros(DAYS)
    none = judge_pot.judge(_books(0.0, 1.0, 7), market, cash, EARLY, seed=1)
    strong = judge_pot.judge(_books(EDGE, 1.0, 8), market, cash, EARLY, seed=1)
    wild = judge_pot.judge(_books(EDGE, 8.0, 8), market, cash, EARLY, seed=1)
    assert not none.passed
    assert none.luck < strong.luck
    assert strong.passed
    assert strong.over_market > 0 > none.over_market
    assert strong.inside >= 0.95
    assert wild.luck == pytest.approx(strong.luck)
    assert wild.inside < 0.95
    assert not wild.passed
    cheap = [judge_book.Book((), b.returns + 0.01) for b in _books(EDGE, 8.0, 8)]
    paid = judge_pot.judge(cheap, market + 0.01, cash + 0.01, EARLY, seed=1)  #: the fall as held
    assert paid.luck == pytest.approx(wild.luck) and paid.inside > wild.inside
    rich = market + 0.0009  #: a market that rose well, and a pot that is that market
    ride = judge_pot.judge([judge_book.Book((), 0.8 * rich)], rich, cash, EARLY)
    assert ride.luck >= 3.16 and ride.inside >= 0.95 and ride.errors == 0 and not ride.passed
    bug = judge_pot.judge(_books(0.001, 1.0, 8), market, cash, EARLY)
    assert bug.errors >= 3.16 and bug.inside >= 0.95 and bug.too_good and not bug.passed
    with pytest.raises(ValueError, match="each day"):
        judge_pot.judge(_books(EDGE, 1.0, 8), market, cash[1:], EARLY)
    for name, drift in (("none", 0.0), ("strong", EDGE)):
        books = {f"{name}-{n}": b.returns.tolist() for n, b in enumerate(_books(drift, 1.0, 9))}
        file = tmp_path / f"{name}.json"
        file.write_text(
            json.dumps(
                {"insample": EARLY, "market": market.tolist(), "cash": [0.0] * DAYS, "books": books}
            ),
            encoding="utf-8",
        )
        assert judge_pot.main(file) == (0 if name == "strong" else 1)
