"""The trawl's board: a plateau's centre wins after costs, a lone peak never."""

from __future__ import annotations

import json
from dataclasses import replace
from itertools import product
from pathlib import Path

import pytest
from test_lab_plateau import (  # noqa: F401 - the fixture is used by name
    FAIL,
    SEVEN,
    _a_rule_at_every_setting,
    _square,
    _verdict,
)

from lab import trawl_board
from lab.folds import Fold, Walked
from lab.plateau import Setting
from lab.rung import Verdict
from lab.trawl_board import Refused, Winner

TEN_YEARS = (0, 3650)
GRID = (SEVEN, SEVEN)


def _tried(days: tuple[int, int] = TEN_YEARS) -> dict[Setting, Verdict]:
    return {s: _verdict(_square(s), str(s), days=days) for s in product(*GRID)}


def _walk(verdict: Verdict) -> Walked[Verdict]:
    return Walked((Fold(verdict, verdict),))


def _judge(
    tried: dict[Setting, Verdict], walk: trawl_board.Walk, again: trawl_board.Rerun
) -> Winner | Refused:
    return trawl_board.judge("row", GRID, tried, 3, walk, again)


def test_a_lone_peak_is_never_a_winner_and_the_plateau_centre_is(tmp_path: Path) -> None:
    tried = _tried()
    best = max(tried, key=lambda s: tried[s].t or 0)
    assert best == (60, 60), "the planted peak is the best score on the grid"
    won = trawl_board.judge("row", GRID, tried, 3, _walk, lambda v: v)
    assert isinstance(won, Winner) and won.setting == ("30", "30") and won.depth == 2
    assert won.rule == "(30, 30)" and won.line == "VUSA.LSE" and won.chance >= 0.9
    assert won.yearly <= 2 and won.worst_in == won.worst_out != None  # noqa: E711
    peak = {s: v for s, v in tried.items() if not all(v in (20, 30, 40) for v in s)}
    alone = trawl_board.judge("row", GRID, peak, 3, _walk, lambda v: v)
    assert isinstance(alone, Refused) and "no plateau" in alone.reason
    trawl_board.write(
        tmp_path / "w.json", [won, replace(alone, row="two"), replace(alone, row="three")]
    )
    board = json.loads((tmp_path / "w.json").read_text(encoding="utf-8"))
    assert [w["setting"] for w in board["winners"]] == [["30", "30"]]
    assert [r["row"] for r in board["refused"]] == ["two", "three"]
    with pytest.raises(ValueError, match="twice"):
        trawl_board.write(tmp_path / "x.json", [won, won])


def test_a_centre_over_the_flag_or_a_bad_fold_or_a_changed_engine_is_refused() -> None:
    same = _tried()
    for days, said in (((0, 100), "yearly"), (TEN_YEARS, "worst fold")):
        walk = _walk if said == "yearly" else _weak()
        out = _judge(_tried(days), walk, lambda v: v)
        assert isinstance(out, Refused) and said in out.reason, out
    weaker = replace(same[30, 30], trades=same[30, 30].trades[1:])
    out = _judge(same, _walk, lambda _: weaker)
    assert isinstance(out, Refused) and "engine" in out.reason


def _weak() -> trawl_board.Walk:
    failing = _verdict(FAIL, "x", days=TEN_YEARS)
    return lambda v: Walked((Fold(v, v), Fold(v, failing)))
