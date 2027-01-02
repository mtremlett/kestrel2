"""RB-381: every strategy's answer, rung by rung, with its figure and mark, kept and printed."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from numpy.typing import NDArray

from lab import judge_board as jb
from lab import (
    judge_counted,
    judge_final,
    judge_path,
    judge_results,
    judge_rung_survival,
    judge_strategies,
    judge_tries,
)
from lab.judge_final import Final, Said, Verdict
from lab.judge_holdings import Holdings

DAY = date(2026, 12, 21)
OVER, AT_LEAST = {"costs", "years", "chance"}, {"market"}  #: the rest must be at most their mark


def _meets(name: str, figure: float | None, mark: float) -> bool:
    """Whether a told figure stands to its mark as its words say; none is a no."""
    if figure is None:
        return False
    if name in OVER:
        return figure > mark
    return figure >= mark if name in AT_LEAST else figure <= mark


def _closes(seed: int, drift: float) -> tuple[NDArray[np.int64], tuple[date, ...]]:
    """Ten kinds' closes over the path's own years: random walks, the last (cash) near still."""
    span = (judge_path.FIRST + timedelta(n) for n in range(judge_path.PLANTED_DAYS))
    days = tuple(d for d in span if d.weekday() < 5)
    size = (len(days), judge_strategies.KINDS)
    steps = np.random.default_rng(seed).normal(drift, 0.01, size)
    steps[:, -1] = 0.0001 + steps[:, -1] / 100
    return np.round(10_000 * np.exp(np.cumsum(steps, axis=0))).astype(np.int64), days


def test_every_rungs_told_figure_stands_to_its_mark_as_the_rung_itself_answers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """On markets that rise, wander and fall, one fund of the last stopped dead, each
    figure is on the side of its mark the rung's own answer says, both answers seen for most."""
    monkeypatch.setattr(
        judge_rung_survival, "named", lambda *_a, **_k: SimpleNamespace(size=None)
    )  #: full size
    assert set(judge_results.RUNG_WORDS) == {r.name for r in jb.BOARD_RUNGS}
    final = {judge_final.LUCK, judge_final.WALK, judge_final.SURVIVAL}
    assert set(judge_results.RUNG_FIGURES) == set(judge_results.RUNG_WORDS) - final
    seen: dict[str, set[bool]] = {name: set() for name in judge_results.RUNG_FIGURES}
    for seed, drift in ((1, 0.0006), (2, 0.0), (3, -0.0006)):
        closes, days = _closes(seed, drift)
        if seed == 3:
            closes[-300:, 2] = closes[-300, 2]
        for strategy in ("trend blend", "asset-class ranking"):
            for rung in jb.BOARD_RUNGS:
                if rung.name not in seen:
                    continue
                h = Holdings(strategy, closes, days)
                yes = jb._asked(strategy, rung, closes, days)
                figure, mark = judge_results.RUNG_FIGURES[rung.name](h, dict(rung.marks))
                assert yes == _meets(rung.name, figure, mark), (rung.name, figure, mark)
                seen[rung.name].add(yes)
    assert {n for n, answers in seen.items() if len(answers) == 2} >= {"costs", "years", "alive"}


def test_the_table_names_each_rung_a_strategy_failed_with_its_figure_and_mark(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A strategy answered now, one answered before this table was kept (its luck figure alone on
    file) and one answered twice, the newest alone told; the same answer again adds no line; the
    counts of verdicts and of each rung's answers close it; a name with none kept is refused."""
    keep = judge_results.keep
    old = {"luck": Said(False, 1.5, 3.16), "walk": Said(True, 4.0, 3.16)}
    at = datetime(2026, 12, 20)
    judge_final.record(tmp_path, "old", Final(Verdict.REFUSED, ("luck",), None), old, at)
    first: dict[str, list[object]] = {"luck": [False, 3.4, 3.87], "crash": [True, 0.1, 0.2]}
    assert keep(tmp_path, "new", "paper trial", first, DAY, "a" * 64)
    assert not keep(tmp_path, "new", "paper trial", first, DAY, "a" * 64)
    untested: dict[str, list[object]] = {**first, "crash": [False, None, 0.2]}
    assert keep(tmp_path, "new", "refused", untested, DAY, "a" * 64)
    assert judge_results.main([], tmp_path) == 0
    *said, picks = capsys.readouterr().out.splitlines()
    assert picks.startswith("CANDIDATES 0 at ") and picks.endswith(": none")
    assert said == [
        "new: REFUSED; FAILED ON luck 3.4 (errors above nothing, at least 3.87), crash nothing to "
        "read (worst fall in a named crash, at most 0.2); passed no rung; gain not kept; "
        "judged 2026-12-21, ladder aaaaaaaaaaaa",
        "old: REFUSED; FAILED ON luck 1.5 (errors above nothing, at least 3.16); passed walk "
        "(figure not kept); gain not kept; judged 2026-12-20, ladder not kept",
        "RESULTS 2 strategies: 2 refused",
        "RUNGS crash 0 yes 1 no, luck 0 yes 2 no, walk 1 yes 0 no",
    ]
    assert judge_results.main(["old"], tmp_path) == 0
    assert capsys.readouterr().out.count("\n") == 1
    assert judge_results.main(["none"], tmp_path) == 1
    assert capsys.readouterr().out == "refused: none has no answer kept\n"


def test_each_answer_tells_its_gain_beside_half_of_it_and_beside_holding_its_funds() -> None:
    """On a planted rising market a strategy's answer keeps its gain a year, half of it, and its
    own funds held from the first day; its line tells all three, an older answer says not kept."""
    span = (judge_path.FIRST + timedelta(n) for n in range(judge_path.PLANTED_DAYS))
    days = tuple(d for d in span if d.weekday() < 5)
    steps = np.random.default_rng(1).normal(0.0006, 0.01, (len(days), judge_strategies.KINDS))
    steps[:, -1] = 0.0001 + steps[:, -1] / 100
    closes = np.round(10_000 * np.exp(np.cumsum(steps, axis=0))).astype(np.int64)
    told = judge_results.told(Holdings("trend blend", closes, days))
    assert set(told) == {"gain", "half", "holding", "beyond"} and told["beyond"] < 0.02
    assert told["half"] == pytest.approx(told["gain"] / 2)
    assert told["holding"] > 0
    row = {"strategy": "trend blend", "verdict": "refused", "rungs": {}, "judged": "2026-12-25"}
    ladder = judge_counted.standing(None)
    words = judge_results.line(row | {"told": told}, ladder)
    assert "gain a year" in words and "half" in words and "holding its funds" in words
    assert "gain not kept" in judge_results.line(row, ladder)
    assert date(2026, 12, 25).isoformat() in words


def test_a_strategy_holding_only_cash_or_nothing_holds_the_cash_fund(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Its own funds are then the cash fund: a figure, never nan."""
    days = tuple(judge_path.FIRST + timedelta(n) for n in range(400))
    closes = np.full((400, judge_strategies.KINDS), 10_000, dtype=np.int64)
    closes[:, -1] = np.round(10_000 * 1.0001 ** np.arange(400))
    for cash in (True, False):
        held = np.zeros_like(closes)
        held[:, -1] = 10 if cash else 0
        monkeypatch.setattr(judge_strategies, "held", lambda *_a, held=held: held)
        got = judge_results.told(Holdings("trend blend", closes, days))
        assert np.isfinite(got["holding"]) and got["holding"] > 0


def test_the_table_picks_candidates_by_the_false_discovery_count_and_passes_none_by_it() -> None:
    """O835: thirty strategies with 3.4 errors beyond the market, of 1,300 tried, are each picked,
    though 5% shared over them all refuses every one; one alone is not. Never picked:
    one whose other rung refused it, one whose luck was unread or too good, one with under 1% a year
    of its own, one with no figure. What a label or survival said keeps none out."""
    market = [False, 3.4, 3.95]

    def row(own: float = 0.02, **rungs: list[object]) -> dict[str, object]:
        plain = {"luck": [True, 3.5, 3.16], "walk": [True, 2.0, 3.16], "market": market}
        return {"rungs": plain | rungs, "told": {"beyond": own}}

    good = {f"s{n:02d}": row() for n in range(30)}
    odd = {
        "walked out": row(walk=[False, 1.0, 3.16]),
        "too good": row(luck=[False, None, 3.16]),
        "tiny": row(own=0.005),
        "blank": row(market=[False, None, 3.95]),
        "a label": row(years=[False, 0.1, 0.0]),
        "by chance": row(chance=[False, 0.5, 0.99]),
        "weak": row(market=[False, 1.0, 3.95]),
    }
    mark, names = judge_results.candidates(good | odd, 1300)
    assert 2.96 < mark < 3.4 < judge_tries.shared(1300)
    assert set(names) == {*good, "a label"}
    assert judge_results.candidates({"s": row()}, 1300) == (judge_tries.shared(1300), ())
