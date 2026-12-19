"""PLUMB 10a-ii: the board keeps each strategy's answer to each rung."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray

from desk.store import Bar
from lab import judge, judge_board
from lab.judge_book import Costs
from lab.judge_kept import Store
from lab.judge_strategies import THE_FOUR

DAY = date(2026, 12, 15)


def _rung(name: str, mark: float = 1.0) -> judge.Rung:
    """A planted rung that never looks at a market."""
    return judge.Rung(name, (("mark", mark),), lambda _w, _m: True)


def _run(
    store: Store,
    rungs: tuple[judge.Rung, ...],
    closes: NDArray[np.int64],
    costs: Costs | None = None,
    days: tuple[date, ...] = (DAY,),
) -> int:
    """Judge the planted rungs through the store; how many answers were asked."""
    calls: list[tuple[str, str]] = []

    def ask(name: str, rung: judge.Rung) -> bool:
        calls.append((name, rung.name))
        return True

    judge_board.extend({}, rungs, judge_board.remembered(store, closes, days, ask, costs), DAY)
    return len(calls)


def test_a_second_run_asks_no_rung_and_a_changed_mark_asks_that_rung_alone(
    tmp_path: Path,
) -> None:
    """A second run on the same prices asks nothing; a new luck mark asks luck alone; a changed
    price or cost asks every answer it touches (PF56 capital, costs, library; PF58 another
    set's prices)."""
    store = Store(tmp_path)
    closes = np.arange(1, 41, dtype=np.int64).reshape(10, 4)
    rungs = (_rung("costs"), _rung("luck"), _rung("years"))
    n = len(THE_FOUR)
    assert _run(store, rungs, closes) == 3 * n
    assert _run(store, rungs, closes) == 0
    moved = (rungs[0], _rung("luck", 3.5), rungs[2])
    assert _run(store, moved, closes) == n  # luck alone, every strategy
    assert _run(store, moved, closes) == 0
    assert _run(store, moved, closes + 1) == 3 * n
    assert _run(store, moved, closes, Costs(commission_bp=9)) == 3 * n
    assert _run(store, moved, closes, Costs(commission_bp=9), (date(2026, 1, 1),)) == 3 * n


def test_a_changed_module_the_answers_lean_on_asks_again_and_a_kept_no_comes_back_no(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The world-drawing module is under the digest, and a kept False is given back as False."""
    store = Store(tmp_path)
    closes = np.arange(1, 41, dtype=np.int64).reshape(10, 4)
    answers: list[bool] = []

    def run() -> int:
        calls: list[int] = []

        def ask(_n: str, _r: judge.Rung) -> bool:
            calls.append(1)
            return False

        got = judge_board.extend(
            {}, (_rung("luck"),), judge_board.remembered(store, closes, (DAY,), ask), DAY
        )
        answers.extend(c.answer for row in got.values() for c in row.values())
        return len(calls)

    assert run() > 0
    assert run() == 0
    assert not any(answers)
    real = Path.read_text

    def edited(self: Path, *a: object, **k: object) -> str:
        return real(self, *a, **k) + ("#" if self.name == "worlds.py" else "")  # type: ignore[arg-type]

    monkeypatch.setattr(Path, "read_text", edited)
    assert run() > 0


def _fresh_process() -> None:
    """Forget what this process found once, as a new start of the command would."""
    for held in vars(judge_board).values():
        getattr(held, "cache_clear", lambda: None)()


def test_a_new_start_with_the_store_proves_no_rung_on_its_planted_markets_again_and_a_changed_rung_alone(  # noqa: E501 - the check is named by the card
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The proof that each rung gives its planted markets their frozen answers is kept in the
    store under the code that made it: a second start asks no planted market again, and a rung
    whose code changed is proved again alone."""
    proved: list[str] = []

    def spied(rung: judge.Rung, _col: object) -> list[str]:
        proved.append(rung.name)
        return []

    monkeypatch.setattr(judge, "faults", spied)
    monkeypatch.setattr(judge_board, "_asked", lambda *_, **__: True)
    lines = tuple(replace(ln, symbol=f"{ln.symbol}T") for ln in judge_board.funds())
    days = [d for d in (date(2020, 1, 1) + timedelta(n) for n in range(1100)) if d.weekday() < 5]
    rng = np.random.default_rng(3)
    bars = {
        ln.symbol: [
            Bar(d, *(Decimal(f"{x:.2f}"),) * 4, 0)
            for d, x in zip(
                days, 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, len(days)))), strict=True
            )
        ]
        for ln in lines
    }
    store = Store(tmp_path)

    def start() -> list[str]:
        _fresh_process()
        proved.clear()
        judge_board.rows(
            lambda ln: bars[ln.symbol],
            lines,
            date(2026, 12, 15),
            store=store,
            only=next(iter(THE_FOUR)),
        )
        return sorted(proved)

    try:
        first = start()
        assert first, "the first start proves every rung"
        assert start() == [], "a second start proves no rung again"
        real = judge_board._code_digest
        monkeypatch.setattr(
            judge_board, "_code_digest", lambda rung: real(rung) + ("+" if rung == "costs" else "")
        )
        assert start() == ["costs"], "only the changed rung is proved again"
        monkeypatch.setitem(judge.OWNER, "dead", "costs")
        assert "years" in start(), "a market given another owner is proved against again"
    finally:
        _fresh_process()
