"""The shuffled search: a search over noise is matched often, a planted edge hardly ever."""

from __future__ import annotations

import random
from collections.abc import Sequence
from decimal import Decimal

import pytest
from test_lab_plateau import FIVE, _AnyRule
from test_lab_rung import FREE, _bars, line_of

from desk.store import Bar
from lab import cell, rung, shuffled_search
from lab.cell import Cell, Key, Trade
from lab.plateau import Setting
from lab.rung import Priced, Verdict

VUSA = line_of("VUSA")


def _judge(c: Cell, bars: Sequence[Bar]) -> Verdict:
    """Thirty gains: the day's move times the sign of the one before, so only an order pays."""
    moves = [b.close / a.close - 1 for a, b in zip(bars, bars[1:], strict=False)]
    size = len(moves) // 30
    gains = [
        sum(
            (
                m * (1 if p > 0 else -1)
                for p, m in zip(moves[n * size :], moves[n * size + 1 :][:size], strict=False)
            ),
            Decimal(0),
        )
        for n in range(30)
    ]
    day = bars[0].day
    priced = tuple(
        Priced(Trade(day, day), 1, Decimal(1), 1 + g, FREE, (day, day), None) for g in gains
    )
    return rung.verdict(Key(c, "code", "data"), priced)


def _share(carry: float) -> Decimal:
    """A walk whose each day carries this share of the day before: 0 is noise, 0.6 an edge."""
    rng, closes, move = random.Random(1), [10.0], 0.0  # noqa: S311 - a repeatable walk
    for _ in range(600):
        move = carry * move + rng.gauss(0, 0.01)
        closes.append(closes[-1] * (1 + move))
    bars = _bars(closes)
    cells: dict[Setting, Cell] = {
        (a,): Cell(f"r{a}", VUSA, bars[0].day, bars[-1].day) for a in FIVE
    }
    return shuffled_search.share("r", [FIVE], {"": cells}, bars, _judge)


def test_a_search_over_noise_is_matched_often_and_a_planted_edge_hardly_ever(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cell, "STRATEGIES", _AnyRule())
    monkeypatch.setattr(shuffled_search, "SEARCHES", 20)
    assert _share(0) > Decimal("0.15")
    assert _share(0.6) <= Decimal("0.1")


def test_a_best_rule_that_only_equals_holding_is_refused_and_a_true_edge_over_it_passes() -> None:
    rng = random.Random(2)  # noqa: S311 - a repeatable night
    held = [rng.gauss(0.002, 0.01) for _ in range(250)]
    noise = [[h + rng.gauss(0, 0.004) for h in held] for _ in range(5)]
    edge = [h + 0.004 + rng.gauss(0, 0.004) for h in held]
    assert shuffled_search.superior(noise, held, "n") > shuffled_search.SPA_P
    assert shuffled_search.superior([*noise, edge], held, "e") <= shuffled_search.SPA_P
    # a hundred rules clearly worse than holding must not raise the bar for one a little better
    for shift, passes in ((-0.002, True), (0.0, False)):
        rng = random.Random(3)  # noqa: S311 - a repeatable night
        held = [rng.gauss(0.002, 0.01) for _ in range(250)]
        poor = [[h + shift + rng.gauss(0, 0.004) for h in held] for _ in range(100)]
        close = [h + 0.0005 + rng.gauss(0, 0.004) for h in held]
        p = shuffled_search.superior([*poor, close], held, "x")
        assert (p <= shuffled_search.SPA_P) is passes
    with pytest.raises(ValueError, match="at least 3"):
        shuffled_search.superior([[1.0, 2.0]], [0.0, 1.0], "x")
