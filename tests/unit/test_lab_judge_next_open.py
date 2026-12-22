"""A strategy whose card trades at the next open is judged at opens by every rung that prices its
holdings (RB-634)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, timedelta
from typing import Any

import numpy as np
import pytest

from lab import (
    judge_board,
    judge_board_crash,
    judge_book,
    judge_rates,
    judge_results,
    judge_rung_chance,
    judge_rung_costs,
    judge_rung_walk,
    judge_strategies,
    judge_walk,
)
from lab.judge_book import FULL, How
from lab.judge_holdings import Holdings
from lab.judge_rung import BOOK_PENCE
from lab.worlds import YEAR

NAME = "a next-open card"
DAYS = tuple(date(2000, 1, 3) + timedelta(n) for n in range(7 * YEAR))


@pytest.fixture
def at() -> Iterator[dict[str, Holdings]]:
    """One rule in and out every other week, its line rising a little each night and falling back
    through each day it buys on: rich at the close it decides on, poor at the open it trades at."""
    n = len(DAYS)
    rng = np.random.default_rng(0)
    line = np.rint(10_000 * np.exp(np.cumsum(0.004 * rng.standard_normal(n) + 0.0004)))
    closes = np.column_stack([line, 10_000 + np.arange(n) // 63]).astype(np.int64)
    decided = np.zeros(closes.shape, dtype=np.int64)
    decided[np.arange(n) % 10 < 5, 0] = FULL * 9 // 10
    opens = closes.copy()
    opens[1:, 0] = np.rint(closes[1:, 0] * np.where(np.arange(1, n) % 10 == 1, 1.01, 1.0))
    names = {"open": NAME, "close": "the same at closes"}
    judge_strategies.register(names["open"], closes, decided, how=How(fills=opens))
    kept = judge_strategies.REGISTERED[names["open"]]
    judge_strategies.register(names["close"], closes, decided)
    judge_strategies.REGISTERED[names["open"]] = kept
    yield {k: Holdings(name, closes, DAYS) for k, name in names.items()}
    judge_strategies.REGISTERED.clear()


def test_a_next_open_strategy_is_walked_at_its_opens(at: dict[str, Holdings]) -> None:
    """Each window's book is the strategy's own at its opens, and dearer opens lower the figure."""
    h, how = at["open"], at["open"].how
    assert how is not None
    windows = [
        judge_walk.Window("a", 5 * YEAR, 6 * YEAR),
        judge_walk.Window("b", 6 * YEAR, 7 * YEAR),
    ]
    costs, held = judge_book.Costs(), h.held()
    got = judge_walk.walk(
        h.closes, lambda c, _: held[: len(c)], (1,), windows, BOOK_PENCE, costs, how
    )
    money = BOOK_PENCE
    for step, w in zip(got.steps, windows, strict=True):
        part = slice(w.start, w.end)
        own = judge_book.run(h.closes[part], held[part], money, costs, how=how.days(part))
        assert step.book.equity == own.equity
        money = own.equity[-1]
    past = slice(0, windows[0].start)
    chosen = judge_book.run(h.closes[past], held[past], BOOK_PENCE, costs, how=how.days(past))
    assert got.steps[0].chosen_on.equity == chosen.equity
    marks = dict(judge_rung_walk.WALK_MARKS)
    opened, closed = (judge_rung_walk.read(at[k], marks)[0] for k in ("open", "close"))
    assert opened is not None and closed is not None and opened < closed - 1


def test_costs_crash_and_chance_read_a_next_open_strategy_at_its_opens(
    at: dict[str, Holdings], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The costs rung and the kept figures price the opens, and chance pays the day it buys on from
    the open, the night it sells on to the open."""
    figures = judge_results.RUNG_FIGURES
    rungs = {r.name: dict(r.marks) for r in judge_board.BOARD_RUNGS}
    costs = {k: figures["costs"](h, rungs["costs"])[0] for k, h in at.items()}
    assert costs["open"] is not None and costs["close"] is not None
    assert costs["open"] < costs["close"]
    floor = {"floor": (costs["open"] + costs["close"]) / 2}
    assert judge_rung_costs.holdings(at["close"], floor)
    assert not judge_rung_costs.holdings(at["open"], floor)
    seen: list[object] = []
    real = judge_book.run

    def run(*a: Any, **k: Any) -> judge_book.Book:
        seen.append(k.get("how"))
        return real(*a, **k)

    monkeypatch.setattr(judge_book, "run", run)
    figures["crash"](at["open"], rungs["crash"])
    assert seen and all(how is not None for how in seen)
    monkeypatch.setattr(judge_rung_chance, "ORDERINGS", 200)
    assert judge_rung_chance.beaten(at["open"]) < judge_rung_chance.beaten(at["close"])


def test_a_crash_inside_a_strategys_own_warm_up_is_kept_as_untested() -> None:
    """On sessions holding every named crash the kept figure is a loss; with a warm-up that ends
    after the first of them there is no figure, as the board's own row says."""
    days = judge_rates._days(25 * YEAR)
    first = judge_board_crash.named(days, 1)[0].first
    closes = np.column_stack([np.full(len(days), 10_000 + k) for k in range(2)]).astype(np.int64)
    asked = np.zeros(closes.shape, dtype=np.int64)
    asked[:, 0] = FULL // 2
    marks = dict(judge_board_crash.BOARD_CRASH.marks)
    got = []
    for warm in (first, first + 1):
        judge_strategies.register(NAME, closes, asked, warm=warm)
        got.append(judge_results.RUNG_FIGURES["crash"](Holdings(NAME, closes, days), marks)[0])
    judge_strategies.REGISTERED.clear()
    assert got[0] is not None and got[1] is None
