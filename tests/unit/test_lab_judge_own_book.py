"""Faults two readers found on 22 Dec 2026 in rungs that read a strategy other than by its one own
book, or on days that were none of its own: each with a planted case the old ladder let through."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, timedelta

import numpy as np
import pytest
from numpy.typing import NDArray

from lab import (
    judge_book,
    judge_luck,
    judge_rung_chance,
    judge_rung_walk,
    judge_strategies,
)
from lab.judge_book import FULL, How
from lab.judge_holdings import Holdings
from lab.judge_rung import BOOK_PENCE
from lab.worlds import YEAR

NAME, YEARS = "a planted rule", 20
DAYS = tuple(date(2000, 1, 3) + timedelta(n) for n in range(YEARS * YEAR))
Grid = NDArray[np.int64]


@pytest.fixture(autouse=True)
def _forgets() -> Iterator[None]:
    """No planted rule outlives its test."""
    yield
    judge_strategies.REGISTERED.clear()


def _closes(yearly: float, cash: float, seed: int = 0, funds: int = 1) -> Grid:
    """Funds that swing 16% a year and gain exactly `yearly` over the years, then a cash fund that
    earns its rate every day."""
    noise = np.random.default_rng(seed).normal(0, 0.01, (len(DAYS), funds))
    noise -= noise.mean(axis=0)
    rate = np.full((len(DAYS), 1), cash / YEAR)
    moves = np.column_stack([noise + yearly / YEAR, rate])
    out: Grid = np.rint(1_000_000 * np.exp(np.cumsum(moves, axis=0))).astype(np.int64)
    return out


def _asks(days: NDArray[np.bool_], closes: Grid, share: int = FULL * 9 // 10) -> Grid:
    """That share asked of the first fund on these days."""
    asked = np.zeros(closes.shape, dtype=np.int64)
    asked[days, 0] = share
    return asked


@pytest.mark.parametrize("how", ["closes", "opens", "a fixed sum"])
def test_the_walk_reads_the_years_after_the_fifth_of_the_one_own_book(how: str) -> None:
    """No year starts from cash with a buy never made, no fixed sum grows with the account, and cash
    is off it: the walk's days are the very days every other rung reads."""
    closes = _closes(0.12, 0.03)
    n = np.arange(len(DAYS))
    asked = _asks(n % 100 < 97 if how == "closes" else n % 40 < 25, closes)
    trades = {
        "closes": None,
        "opens": How(fills=np.rint(closes * 1.001).astype(np.int64)),
        "a fixed sum": How(fixed=True),
    }[how]
    judge_strategies.register(NAME, closes, asked, how=trades)
    h = Holdings(NAME, closes, DAYS)
    own = h.own_book()[0].returns[5 * YEAR :]
    assert judge_rung_walk.read(h, {"mark": 3.16})[0] == pytest.approx(judge_luck.stand(own))


@pytest.mark.parametrize(("yearly", "at"), [(0.12, 3.16), (0.10, 2.0)])
def test_a_rule_lifted_over_a_mark_by_the_cash_rate_alone_is_not_walked_through(
    yearly: float, at: float
) -> None:
    """In a fund that gains 12% or 10% a year while cash pays 6%: over nothing it stands past the
    mark for real money, or for paper; over cash it does not."""
    closes = _closes(yearly, 0.06)
    judge_strategies.register(NAME, closes, _asks(np.ones(len(DAYS), dtype=bool), closes))
    h, mark = Holdings(NAME, closes, DAYS), {"mark": at}
    raw = h.book(BOOK_PENCE, judge_book.Costs()).returns[5 * YEAR :]
    assert judge_luck.stand(raw) >= mark["mark"]
    assert not judge_rung_walk.holdings(h, mark)


def test_a_rule_whose_past_holdings_change_with_later_days_is_refused_by_the_walk(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    closes = np.repeat(_closes(0.1, 0.0), 5, axis=1)

    def peeks(seen: Grid) -> Grid:
        return _asks(np.full(len(seen), bool(seen[-1, 0] > seen[-2, 0])), seen)

    monkeypatch.setattr(judge_strategies, "THE_FOUR", {"trend blend": peeks})
    with pytest.raises(ValueError, match="trend blend: holdings by day .* on later days"):
        judge_rung_walk.read(Holdings("trend blend", closes, DAYS), {"mark": 3.16})


@pytest.mark.parametrize("opens", [False, True])
def test_a_rule_always_in_that_moves_its_weight_by_a_coin_is_no_better_than_chance(
    opens: bool,
) -> None:
    """At closes or at the next open. Never out of the market, so held or not held alone it seemed
    to have nothing to shuffle."""
    closes = _closes(0.08, 0.0)
    coin = np.random.default_rng(1).integers(0, 2, len(DAYS)) == 1
    asked = np.where(coin[:, None], _asks(~coin | coin, closes), _asks(~coin | coin, closes, 3000))
    shift = 0.004 * np.random.default_rng(2).standard_normal(closes.shape)
    how = How(fills=np.rint(closes * np.exp(shift)).astype(np.int64)) if opens else None
    judge_strategies.register(NAME, closes, asked.astype(np.int64), warm=1, how=how)
    rung = dict(judge_rung_chance.CHANCE_RUNG.marks)
    assert not judge_rung_chance.holdings(Holdings(NAME, closes, DAYS), rung)
