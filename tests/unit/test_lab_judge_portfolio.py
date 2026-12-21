"""RB-407 (a): the whole paper portfolio is asked the board's rungs, the market rung with them."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pytest

from lab import judge_board, judge_portfolio, judge_rates, judge_strategies
from lab.judge_book import FULL


def _grid(*weights: int) -> np.ndarray:  # type: ignore[type-arg]
    row = np.zeros(judge_strategies.KINDS, dtype=np.int64)
    row[: len(weights)] = weights
    return np.tile(row, (4, 1))


def test_the_portfolio_never_holds_more_than_its_strategies_do_between_them() -> None:
    got = judge_portfolio.together({"a": _grid(FULL), "b": _grid(0, FULL), "c": _grid(1, 1)})
    assert got.dtype == np.int64 and (got.sum(axis=1) <= FULL).all()
    assert got[0, 0] == (FULL + 1) // 3 and got[0, 1] == (FULL + 1) // 3
    assert (judge_portfolio.together({"a": _grid(7)}) == _grid(7)).all()
    with pytest.raises(ValueError, match="no strategy is on paper"):
        judge_portfolio.together({})
    with pytest.raises(ValueError, match="b \\(3, 10\\)"):
        judge_portfolio.together({"a": _grid(1), "b": _grid(1)[:3]})


def _decided(kind: str, seed: int) -> tuple[np.ndarray, np.ndarray, tuple[date, ...]]:  # type: ignore[type-arg]
    """A planted strategy's decisions, the closes and the days, as the board is handed them."""
    closes, days = judge_rates.on_board(kind, seed)
    return judge_strategies.REGISTERED[judge_rates.ON_BOARD][1], closes, days


def test_a_portfolio_that_only_rides_the_market_is_refused_by_the_market_rung() -> None:
    """Two strategies that each hold the market at a different size are the market still."""
    ride, closes, days = _decided("ride", 204)
    got = judge_portfolio.judged({"whole": ride, "part": ride // 3}, closes, days)
    assert got.final is not None and "market" in got.final.refused
    assert set(got.said) == {r.name for r in judge_board.BOARD_RUNGS}
    judge_strategies.REGISTERED.clear()


def test_with_nothing_on_paper_it_says_so_and_reads_no_price(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def door(_: object) -> list[object]:
        raise AssertionError("no price may be read")

    assert judge_portfolio.main(tmp_path, door) == 0  # type: ignore[arg-type]
    assert "no strategy is on paper" in capsys.readouterr().out
