"""Root-blocker row 417: the market rung asks a strategy's book against its lines at equal risk."""

from __future__ import annotations

import numpy as np

from lab import judge_book
from lab.judge_rung_market import MARKET_MARKS, stands_holdings

DAYS = 2500


def _asked(edge: float) -> bool:
    """Ten funds rising together and a cash fund; a book half in the ten held equally, half in
    cash, with a day of its own beside; the rung asked of the book on the funds' closes."""
    rng = np.random.default_rng(417)
    common = rng.normal(0.0006, 0.009, DAYS)
    funds = [common + rng.normal(0.0, 0.004, DAYS) for _ in range(10)]
    moves = np.stack([*funds, np.zeros(DAYS)])
    closes = np.round(1_000_000 * np.exp(np.cumsum(np.log1p(moves), axis=1))).astype(np.int64)
    over = closes[:, 1:] / closes[:, :-1] - 1
    book = 0.5 * over.mean(axis=0) + rng.normal(edge, 0.003, DAYS - 1)
    return stands_holdings(judge_book.Book((), np.r_[0.0, book]), closes.T, dict(MARKET_MARKS))


def test_a_half_risk_edge_passes_the_market_rung_and_a_plain_half_holder_does_not() -> None:
    """In a market rising every year, a book half in the funds held equally and half in cash,
    with a true edge of its own, is refused today only because the funds held at full size rise
    faster than its edge; held at the book's own risk what is left is its edge, and it passes.
    A half holder with no edge of its own is refused either way."""
    assert _asked(0.0003)
    assert not _asked(0.0)
