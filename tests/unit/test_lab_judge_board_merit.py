"""RB-382: a catalogue rule's luck told at both marks, its own merit's and the many tries', and
what the board's one answer makes of a figure between them; no rule's row hangs on another's."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterator, Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from numpy.typing import NDArray

from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    judge,
    judge_catalogue,
    judge_counted,
    judge_facts,
    judge_final,
    judge_results,
    judge_strategies,
    judge_tries,
)
from lab import judge_board as jb
from lab.judge_book import FULL
from lab.judge_final import LUCK, SURVIVAL, TRIAL_FLOOR, WALK

RAN, DAYS = date(2026, 12, 14), 2600
RULE, OTHER = "donchian_channel_breakout", "ema_cross"
Door = Callable[[Line], Sequence[Bar]]
#: days in fifty held in the one fund that rises: luck under its trial floor, short of its own
#: mark, between the two marks, and over both
NONE, SHORT, BETWEEN, OVER = 20, 30, 45, 50


@pytest.fixture(scope="module")
def door() -> Door:
    """The ten funds with dividends in: the second truly rises, the rest wander."""
    steps = np.random.default_rng(2).normal(0, 0.01, (DAYS, judge_strategies.KINDS))
    steps[:, 1] += 0.00122
    closes = np.round(10_000 * np.exp(np.cumsum(steps, axis=0))).astype(np.int64)
    days = [date(2020, 1, 1) + timedelta(n) for n in range(DAYS)]
    held = {
        line.symbol + TAG: [
            Bar(d, *(Decimal(int(c)) / 100,) * 4, 0)
            for d, c in zip(days, closes[:, i], strict=True)
        ]
        for i, line in enumerate(jb.funds())
    }
    return lambda line: held[line.symbol]


@pytest.fixture(autouse=True)
def _given(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    """The board's rungs handed over proved and counted; no rule left registered."""
    facts = "".join(
        f'["{n}"]\nmarket = "mix"\nfill = "next open"\nfigures = "none printed"\n'
        for n in {n.split("[")[0] for n in judge_catalogue.fed()}
    )
    (tmp_path / "facts.toml").write_text(facts, encoding="utf-8")
    monkeypatch.setattr(judge_facts, "RULE_FACTS", tmp_path / "facts.toml")
    monkeypatch.setattr(jb, "_up", lambda: jb.BOARD_RUNGS)
    monkeypatch.setattr(judge_counted, "standing", lambda _: judge_counted.Standing("c" * 64))
    yield
    judge_strategies.REGISTERED.clear()


def _holds(monkeypatch: pytest.MonkeyPatch, on: dict[str, int]) -> None:
    """Each rule named holds the rising fund that many days in fifty, and trades."""

    def decided(name: str, _: object) -> NDArray[np.int64]:
        out = np.zeros((DAYS, judge_strategies.KINDS), dtype=np.int64)
        n = np.arange(DAYS)
        out[:, 1] = np.where((n % 50 < on[name]) & (n % 150 != 149), FULL, 0)
        return out

    monkeypatch.setattr(judge_catalogue, "decided", decided)


def _others(monkeypatch: pytest.MonkeyPatch, near: dict[str, float]) -> None:
    """Luck asked for real; every other rung says yes, but the walk or survival named in `near`,
    which says no at that figure, under its own mark of 3."""
    monkeypatch.setattr(judge_final, "SAME", -math.inf)  #: holding is not asked here (O734)
    asked = jb._asked

    def ask(name: str, rung: judge.Rung, closes: object, days: object) -> bool:
        if rung.name == LUCK:
            return asked(name, rung, closes, days)  # type: ignore[arg-type]
        return rung.name not in near

    monkeypatch.setattr(jb, "_asked", ask)
    walk, fall = near.get(WALK, 4.0), near.get(SURVIVAL, 4.0)
    survived = SimpleNamespace(figure=fall, mark=3.0, size=1.0)
    monkeypatch.setitem(jb.RUNG_FILES, WALK, SimpleNamespace(read=lambda *_: (walk, 3.0)))
    monkeypatch.setitem(
        jb.RUNG_FILES,
        SURVIVAL,
        SimpleNamespace(read=lambda *_, **__: survived, per_year=lambda *_: 1.0, SURVIVAL_SEED=0),
    )


def _final(row: str) -> str:
    return row.rpartition(jb.FINAL)[2].partition("; judged")[0]


TRIED = "short of the mark: "
BOTH = "own-merit mark 3.16 {}, many-tries mark {} {}"


@pytest.mark.parametrize(
    ("on", "near", "marks", "said"),
    [
        (OVER, {}, ("cleared", "cleared"), jb.PASSED),
        (BETWEEN, {}, ("cleared", "not cleared"), jb.PASSED),
        (SHORT, {}, ("not cleared", "not cleared"), jb.PASSED),
        (NONE, {}, ("not cleared", "not cleared"), jb.PASSED),  #: luck is a label (O742)
        (
            BETWEEN,
            {WALK: 1.99},
            ("cleared", "not cleared"),
            "paper trial (short of the mark: walk)",
        ),
        (
            BETWEEN,
            {SURVIVAL: 1.99},
            ("cleared", "not cleared"),
            jb.PASSED,  #: survival sizes only (O742)
        ),
        (OVER, {WALK: 1.99}, ("cleared", "cleared"), "paper trial (short of the mark: walk)"),
        (
            OVER,
            {SURVIVAL: 1.99},
            ("cleared", "cleared"),
            jb.PASSED,  #: survival sizes only (O742)
        ),
    ],
)
def test_a_catalogue_rule_between_its_two_luck_marks_is_a_paper_trial_and_over_both_is_passed(
    door: Door,
    monkeypatch: pytest.MonkeyPatch,
    on: int,
    near: dict[str, float],
    marks: tuple[str, str],
    said: str,
) -> None:
    """Through the board's own command: the row tells both marks and which the figure clears; a
    walk or survival that fails under the trial's floor is never a trial, whatever luck says."""
    assert max(near.values(), default=0) < TRIAL_FLOOR
    _holds(monkeypatch, {RULE: on})
    _others(monkeypatch, near)
    row = jb.command(door, RAN, only=RULE)[0]
    many = judge_tries.mark(judge_tries.count(jb._tried_with(RULE, ())))
    assert many > judge_tries.FLOOR_MARK
    assert BOTH.format(marks[0], f"{many:.2f}", marks[1]) in row, row
    assert _final(row) == said, row


def test_a_rules_row_is_the_same_whichever_rule_is_judged_before_it_and_however_that_one_scored(
    door: Door, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Asked alone, after another that scores high, after one that scores low, and before it, all
    answers kept in one folder: one row, and one kept line of figures and marks."""
    _others(monkeypatch, {})
    monkeypatch.setattr(judge_results, "RUNG_FIGURES", {})
    said = set()
    for n, (score, order) in enumerate(
        ((OVER, (RULE,)), (OVER, (OTHER, RULE)), (NONE, (OTHER, RULE)), (OVER, (RULE, OTHER)))
    ):
        _holds(monkeypatch, {RULE: BETWEEN, OTHER: score})
        rows = {name: jb.command(door, RAN, only=name, keep=tmp_path)[0] for name in order}
        assert n == 0 or rows[OTHER].partition("; ")[2] != rows[RULE].partition("; ")[2]
        said.add(rows[RULE])
    assert len(said) == 1
    kept = judge_results.newest(tmp_path)
    assert kept[RULE]["verdict"] == jb.PASSED and kept[RULE]["rungs"][LUCK][0] is False  #: a label
    lines = (tmp_path / judge_results.RESULTS).read_text(encoding="utf-8").splitlines()
    assert sum(f'"strategy": "{RULE}"' in line for line in lines) == 1
