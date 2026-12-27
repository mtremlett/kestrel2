"""Weights by each fund's calm: one over its swing over a stated window, never borrowing."""

from __future__ import annotations

import importlib
import importlib.util
from decimal import Decimal

import pytest


def _closes(moves: list[Decimal]) -> list[Decimal]:
    """Closes from a run of daily moves, each exactly that fraction of the close before."""
    out = [Decimal(100)]
    for move in moves:
        out.append(out[-1] * (1 + move))
    return out


def _swing(pct: str, days: int) -> list[Decimal]:
    """A fund moving up and down by the same share each day, its swing that share."""
    step = Decimal(pct) / 100
    return [step if day % 2 == 0 else -step for day in range(days)]


def test_funds_are_weighted_by_one_over_their_swing_in_the_window_alone_never_borrowing() -> None:
    """Three funds swinging 1%, 2% and 4% a day over a 20-day window weigh 4/7, 2/7 and 1/7;
    wild days before the window change nothing; a fund too short for it is refused by name."""
    assert importlib.util.find_spec("lab.block_weights") is not None, "no maker of calm weights"
    block_weights = importlib.import_module("lab.block_weights")
    calm = {
        "A": _closes(_swing("1", 20)),
        "B": _closes(_swing("2", 20)),
        "C": _closes(_swing("4", 20)),
    }
    got = block_weights.weights(calm, 20)
    assert set(got) == {"A", "B", "C"}
    for name, want in (("A", 4 / 7), ("B", 2 / 7), ("C", 1 / 7)):
        assert float(got[name]) == pytest.approx(want, abs=1e-9), name
    assert sum(got.values()) <= 1
    wild = {
        name: _closes([*_swing("30", 10), *_swing(pct, 20)])
        for name, pct in (("A", "1"), ("B", "2"), ("C", "4"))
    }
    again = block_weights.weights(wild, 20)
    for name in ("A", "B", "C"):
        assert float(again[name]) == pytest.approx(float(got[name]), abs=1e-9), name
    with pytest.raises(ValueError, match="SHORT"):
        block_weights.weights({**calm, "SHORT": _closes(_swing("1", 5))}, 20)
    with pytest.raises(ValueError, match="FLAT"):
        block_weights.weights({**calm, "FLAT": [Decimal(100)] * 21}, 20)
