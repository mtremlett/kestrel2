"""RB-1109: how many different bets a pot of books really holds, told beside its answer."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from lab import judge_pot


def test_the_pot_says_how_many_different_bets_it_holds_and_a_copy_adds_none(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two unlike books twice over: of six pairs two are one and four nothing, a third on average,
    so 4 / (1 + 3 / 3) is 2 bets, and 4 / (1 + 3 x 0.7) is 1.29 in a crash. What cash paid is
    in every book alike and makes none of them one bet; a book flat, or of cash alone, is refused."""
    market, a, b = np.random.default_rng(5).normal(0.0, 0.01, (3, 2000))
    cash = np.random.default_rng(6).normal(0.0001, 0.01, 2000)
    a, b = a - a.mean(), b - b.mean()
    b = b - a * (a @ b) / (a @ a)  #: exactly unlike the first
    b *= a.std() / b.std()
    against = b * 0.75**0.5 - a / 2 + 0.0003  #: moves half against the first
    a, b = a + 0.0003, b + 0.0003
    cases = {
        "real bets 2.00 of 4, 1.29 in a crash": {"a": a, "a2": a, "b": b, "b2": b},
        "real bets 1.92 of 5, 1.32 in a crash": {"a": a, "a2": a, "a3": a, "b": b, "b2": b},
        "real bets 2.00 of 2, 1.18 in a crash": {"a": a, "against": against},
        "real bets 1.00 of 2, 1.00 in a crash": {"a": a, "a2": a},
        "real bets 1.00 of 1, 1.00 in a crash": {"a": a},
    }
    file = tmp_path / "pot.json"
    said = {"insample": 1000, "market": (market + cash).tolist(), "cash": cash.tolist()}
    for wants, books in cases.items():
        days = {name: (book + cash).tolist() for name, book in books.items()}
        file.write_text(json.dumps(said | {"books": days}), encoding="utf-8")
        judge_pot.main(file)
        assert wants in capsys.readouterr().out.splitlines(), sorted(books)
    for idle in ([0.0003] * 2000, cash.tolist()):
        still = {"books": {"a": (a + cash).tolist(), "idle": idle}}
        file.write_text(json.dumps(said | still), encoding="utf-8")
        with pytest.raises(ValueError, match="idle never moves"):
            judge_pot.main(file)
