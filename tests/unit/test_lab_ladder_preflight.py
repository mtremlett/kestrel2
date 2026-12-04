"""EPON's pre-flight in seconds: whether the set would start on main now, each refusal named."""

from __future__ import annotations

import sys

import pytest
from test_lab_rung import AAPL, SHAPE, _bars

from lab import ladder, ladder_pool, ladder_preflight
from lab.cell import Cell

PLAN = """## The RUNGS lane's book
- [ ] **EPON first**
      {id: rungs-epon-first; files: lab/x.py; after: rungs-a, rungs-b; check: x}
- [x] A {id: rungs-a; check: x}
- [ ] B, its note wrapped
      {id: rungs-b; check: x}
"""


def _never(*_: object) -> str:
    raise AssertionError("the pre-flight ran a cell")


def test_the_epon_preflight_names_each_refusal_without_running_a_cell(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for runs in (ladder, ladder_pool):
        monkeypatch.setattr(runs, "run", _never)
    week = _bars(SHAPE)[3:7]  #: Monday 4 to Thursday 7 January 2010
    todo = [Cell("breakout_20_10", AAPL, week[0].day, week[-1].day)]
    holed = {AAPL: [*week[:1], *week[2:]]}  #: Tuesday 5 January missing, a session of US
    ticked = PLAN.replace("- [ ] B", "- [x] B")
    assert ladder_preflight.refusals(ticked, todo, lambda _: week, {}) == ()
    said = ladder_preflight.refusals(PLAN, todo, lambda line: holed.get(line, week), {})
    gap = f"AAPL has no bar on {week[1].day}, a session of US"
    assert said == ("the gate's box rungs-b is open", gap)
    named = {"AAPL": frozenset({week[1].day})}  #: no source holds it: left out, as the set does
    assert ladder_preflight.refusals(ticked, todo, lambda line: holed.get(line, week), named) == ()
    assert ladder_preflight.refusals("", todo, lambda _: week, {}) == (
        "the plan holds no gate box rungs-epon-first",
    )
    monkeypatch.setitem(sys.modules, "lab.ladder_pool", None)  #: the pool cannot be imported
    renamed = ticked.replace("{id: rungs-b;", "{id: rungs-c;")
    *gate, pool = ladder_preflight.refusals(renamed, todo, lambda _: week, {})
    assert gate == ["the gate's box rungs-b is missing"] and pool.startswith("the pool cannot")
    assert ladder_preflight.main({}) == 1, "the runner's call names the pool before its imports"
