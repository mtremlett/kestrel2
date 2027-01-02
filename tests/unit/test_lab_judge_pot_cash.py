"""A pot of plain cash, or one that only rides the market, is no edge and is refused (RB-1270)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from lab import judge_pot

DAYS, EARLY = 5040, 2520  #: twenty years of days, the first ten to weigh by
CASH = 0.02 / 252  #: a bill's gain each day
MARKET_OF = {"cash": 0.0, "nine parts cash": 0.1, "half cash": 0.5, "market alone": 1.0}


def _pot(home: Path, name: str, seed: int, share: float, own: float = 0.0) -> Path:
    """The file of a pot of two books: `share` of the market and the rest in cash, and, where told,
    a true gain of its own each day with a swing of its own beside it."""
    rng = np.random.default_rng(seed)
    market = rng.normal(0.0003, 0.01, DAYS)
    cash = CASH + rng.normal(0.0, 2e-5, DAYS)
    books = {}
    for n in range(2):
        skill = rng.normal(own, 0.004, DAYS) if own else rng.normal(0.0, 2e-5, DAYS)
        books[f"{name} {n}"] = (share * market + (1 - share) * cash + skill).tolist()
    said = {"insample": EARLY, "market": market.tolist(), "cash": cash.tolist(), "books": books}
    file = home / f"{name}-{seed}.json"
    file.write_text(json.dumps(said), encoding="utf-8")
    return file


def test_a_pot_of_cash_or_of_the_market_alone_is_refused_and_a_true_edge_still_passes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The command's own answer on made-up pots: cash, cash with a little of the market, half of
    each and the market alone all fail on every market drawn; books with a true gain over cash of
    their own still pass; and a file that says nothing of cash is refused, never judged as if cash
    had paid nothing."""
    passed = [
        (name, seed)
        for name, share in MARKET_OF.items()
        for seed in range(10)
        if judge_pot.command([str(_pot(tmp_path, name, seed, share))], {}) == 0
    ]
    assert passed == [], "a pot with no skill of its own passed the last gate before real money"
    for seed in (0, 3, 4, 6):  #: a yearly Sharpe under 2 as a pot, over four errors above cash
        assert judge_pot.command([str(_pot(tmp_path, "edge", seed, 0.2, 0.00026))], {}) == 0
    file = _pot(tmp_path, "edge", 0, 0.2, 0.00026)
    said = json.loads(file.read_text(encoding="utf-8"))
    del said["cash"]
    file.write_text(json.dumps(said), encoding="utf-8")
    capsys.readouterr()
    assert judge_pot.command([str(file)], {}) == 2
    assert "cash" in capsys.readouterr().err
