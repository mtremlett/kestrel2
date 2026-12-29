"""PLUMB 10a-ii: the board keeps each strategy's answer to each rung."""

from __future__ import annotations

import json
import re
import threading
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray

from desk.lines import Line
from desk.store import Bar
from lab import cell, judge, judge_board, judge_final
from lab import judge_board as jb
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

    def spied(rung: judge.Rung) -> bool:
        proved.append(rung.name)
        return True

    monkeypatch.setattr(judge_board, "_stands", spied)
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
            judge_board, "_code_digest", lambda rung: real(rung) + ("+" if rung == "crash" else "")
        )
        assert start() == ["crash"], "only the changed rung is proved again"
        monkeypatch.setitem(judge.OWNER, "dead", "costs")
        assert "years" in start(), "a market given another owner is proved against again"
    finally:
        _fresh_process()


RUN = date(2026, 12, 21)
LUCK = judge_final.LUCK


def test_a_kept_answer_names_the_code_that_gave_it_and_the_luck_figure_and_mark_it_was_judged_at(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A strategy the board judges is kept with the version of the code that judged it and its luck
    figure beside the mark asked; the same answer at the same mark adds nothing, whatever the
    code; the same answer at a higher mark is a new line, and the newest line is the one read."""
    monkeypatch.setattr(jb, "_up", lambda: jb.BOARD_RUNGS)
    days = [d for d in (date(2015, 1, 1) + timedelta(n) for n in range(2200)) if d.weekday() < 5]
    rng = np.random.default_rng(3)
    lines = jb.funds()
    prices = {
        ln.symbol: 100 * np.exp(np.cumsum(rng.normal(0.0002, 0.001 if i == 9 else 0.01, len(days))))
        for i, ln in enumerate(lines)
    }

    def door(line: Line) -> list[Bar]:
        closes = prices[line.symbol]
        return [Bar(d, *(Decimal(f"{c:.2f}"),) * 4, 0) for d, c in zip(days, closes, strict=True)]

    row = jb.rows(door, lines, RUN, only="trend blend", keep=tmp_path)[0]
    path = tmp_path / judge_final.VERDICTS
    (kept,) = (json.loads(text) for text in path.read_text(encoding="utf-8").splitlines())
    assert kept["code_sha"] == cell.code_version(module="lab.judge_board")
    figure, mark = kept["luck"]
    assert mark == 3.16 and f"luck figure {figure:.2f} (mark {mark})" in row

    got = judge_final.Final(judge_final.Verdict.PASSED, (), 0.2)
    at, home = datetime(2026, 12, 21), tmp_path / "again"
    first = {LUCK: judge_final.Said(True, 4.5, 3.16)}
    raised = {LUCK: judge_final.Said(True, 4.5, 3.9)}
    assert judge_final.record(home, "planted", got, first, at, "one")
    assert not judge_final.record(home, "planted", got, first, at, "two")
    assert judge_final.record(home, "planted", got, raised, at, "two")
    again = (home / judge_final.VERDICTS).read_text(encoding="utf-8").splitlines()
    assert [json.loads(text)["luck"] for text in again] == [[4.5, 3.16], [4.5, 3.9]]
    assert judge_final.passed_strategies(home / judge_final.VERDICTS) == ("planted",)


def test_each_rung_proof_is_said_as_it_lands_made_then_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Each rung's planted proof is said on its own line as it lands: the rung, whether it
    stands, whether it was made or kept, and its seconds, so a run cut short says how far it got."""
    two = judge.WRITTEN[:2]
    monkeypatch.setattr(judge_board, "BOARD_RUNGS", two)
    monkeypatch.setattr(judge_board, "_stands", lambda rung: rung.name == two[0].name)
    store = Store(tmp_path)
    for came in ("made", "kept"):
        capsys.readouterr()
        judge_board._proved(store)
        said = capsys.readouterr()
        lines = [ln for ln in (said.out + said.err).splitlines() if ln.strip()]
        assert len(lines) == 2, lines
        for rung, stands in zip(two, (True, False), strict=True):  #: they land in any order
            (line,) = (ln for ln in lines if re.search(rf"\b{re.escape(rung.name)}\b", ln))
            if stands:
                assert re.search(r"\bstands\b", line) and "not" not in line, line
            else:
                assert re.search(r"\bdoes not stand\b", line), line
            assert re.search(rf"\b{came}\b", line), line
            assert re.search(r"\d+(\.\d+)? s\b", line), line


def test_the_rungs_proofs_not_yet_kept_are_made_side_by_side(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every rung's planted proof not yet kept is made at once: a proof stands here only when all
    three are in hand together, so a board that makes them one by one keeps the last alone."""
    three = judge.WRITTEN[:3]
    monkeypatch.setattr(judge_board, "BOARD_RUNGS", three)
    in_hand: list[str] = []
    lock, all_in = threading.Lock(), threading.Event()

    def stands(rung: judge.Rung) -> bool:
        with lock:
            in_hand.append(rung.name)
            if len(in_hand) == len(three):
                all_in.set()
        return all_in.wait(timeout=2)

    monkeypatch.setattr(judge_board, "_stands", stands)
    assert judge_board._proved(Store(tmp_path)) == three
