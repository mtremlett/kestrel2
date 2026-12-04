"""The trawl's board: a plateau's centre wins after costs, a lone peak never."""

from __future__ import annotations

import json
from dataclasses import replace
from itertools import product
from pathlib import Path

import pytest
from test_lab_plateau import (  # noqa: F401 - the fixture is used by name
    FAIL,
    PASS,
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
SEVEN_AND_FORTY = 49  #: the grid's settings, each a trial
STRONG = "0.02"


def _strong(setting: Setting) -> str:
    """The plateau's edge raised to one that survives forty-nine trials of luck."""
    return STRONG if _square(setting) == PASS else _square(setting)


def _tried(days: tuple[int, int] = TEN_YEARS) -> dict[Setting, Verdict]:
    return {s: _verdict(_strong(s), str(s), days=days) for s in product(*GRID)}


def _walk(verdict: Verdict) -> Walked[Verdict]:
    return Walked((Fold(verdict, verdict),))


def _judge(
    tried: dict[Setting, Verdict], walk: trawl_board.Walk, again: trawl_board.Rerun
) -> Winner | Refused:
    return trawl_board.judge("row", GRID, tried, SEVEN_AND_FORTY, walk, again)


def test_a_lone_peak_is_never_a_winner_and_the_plateau_centre_is(tmp_path: Path) -> None:
    tried = _tried()
    best = max(tried, key=lambda s: tried[s].t or 0)
    assert best == (60, 60), "the planted peak is the best score on the grid"
    won = trawl_board.judge("row", GRID, tried, SEVEN_AND_FORTY, _walk, lambda v: v)
    assert (
        isinstance(won, Winner)
        and won.trials == SEVEN_AND_FORTY
        and won.setting == ("30", "30")
        and won.depth == 2
    )
    assert won.rule == "(30, 30)" and won.line == "VUSA.LSE" and won.chance >= 0.9
    assert won.yearly <= 2 and won.worst_in == won.worst_out != None  # noqa: E711
    peak = {s: v for s, v in tried.items() if not all(v in (20, 30, 40) for v in s)}
    alone = trawl_board.judge("row", GRID, peak, SEVEN_AND_FORTY, _walk, lambda v: v)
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
    many = trawl_board.judge("row", GRID, same, 10**6, _walk, lambda v: v)
    assert isinstance(many, Refused) and "deflated" in many.reason, many
    with pytest.raises(ValueError, match="trials for 49 settings"):
        trawl_board.judge("row", GRID, same, 3, _walk, lambda v: v)
    weaker = replace(same[30, 30], trades=same[30, 30].trades[1:])
    out = _judge(same, _walk, lambda _: weaker)
    assert isinstance(out, Refused) and "engine" in out.reason


def _weak() -> trawl_board.Walk:
    failing = _verdict(FAIL, "x", days=TEN_YEARS)
    return lambda v: Walked((Fold(v, v), Fold(v, failing)))


def test_a_setting_winning_on_one_line_is_never_generic() -> None:
    both = {
        "VUSA": _tried(),
        "ISF": {s: _verdict(_strong(s), str(s), "ISF", (0, 7300)) for s in _tried()},
    }
    won = trawl_board.generic("row", GRID, both, SEVEN_AND_FORTY, _walk, lambda v: v)
    assert isinstance(won, Winner) and won.kind == trawl_board.GENERIC and won.line == "ALL"
    assert (
        won.setting == ("30", "30")
        and _judge(_tried(), _walk, lambda v: v).kind == "ticker-specific"
    )
    flat = {s: _verdict(FAIL, str(s), "ISF", (0, 7300)) for s in _tried()}
    one = trawl_board.generic("row", GRID, {"VUSA": _tried(), "ISF": flat}, 49, _walk, lambda v: v)
    assert isinstance(one, Refused) and "ticker-specific" in one.reason and "VUSA" in one.reason
    with pytest.raises(ValueError, match="trials for 49 settings"):
        trawl_board.generic("row", GRID, both, 3, _walk, lambda v: v)
    with pytest.raises(ValueError, match="1 lines pooled"):
        trawl_board.generic("row", GRID, {"VUSA": _tried()}, 49, _walk, lambda v: v)
