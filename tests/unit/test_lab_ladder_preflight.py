"""EPON's pre-flight in seconds: whether the set would start on main now, each refusal named."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from dataclasses import replace

import pytest
from test_lab_rung import AAPL, SHAPE, _bars

from desk import lines
from desk.store import Bar
from lab import ladder, ladder_parts, ladder_pool, ladder_preflight, market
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


def test_a_named_hole_in_the_market_leaves_out_its_cells_never_the_set() -> None:
    week, spy = _bars(SHAPE)[3:7], market.line_for("SPY")
    cut, clear = (Cell("breakout_20_10", AAPL, week[n].day, week[-1].day) for n in (0, 2))
    bars = {spy: [*week[:1], *week[2:]]}  #: SPY, AAPL's market, misses Tuesday 5 January
    read, plan = (lambda line: bars.get(line, week)), PLAN.replace("- [ ] B", "- [x] B")
    gap = f"SPY has no bar on {week[1].day}, a session of US"
    assert ladder_preflight.refusals(plan, [cut, clear], read, {}) == (gap,), "unnamed: refused"
    named = {"SPY": frozenset({week[1].day})}  #: no source holds it: its cell out, the rest judged
    assert ladder_preflight.refusals(plan, [cut, clear], read, named) == ()
    why = "AAPL (US): left out, its market SPY's 1 session no source holds (the greenkeeper's)"
    assert ladder_preflight.holed([cut, clear], read, named) == {
        cut: f"{why}, the first {week[1].day}"
    }


def test_the_preflight_finds_a_market_held_only_among_the_reference_lines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    week, vuag = _bars(SHAPE)[3:7], market.line_for("VUAG")
    spx = replace(market.line_for("SPY"), symbol="SPX")  #: a series never traded, only referred to
    monkeypatch.setattr(lines, "REFERENCE", (spx,))
    monkeypatch.setitem(ladder_parts.PROXIES, "VUAG", "SPX")  #: VUAG's proxy and its market
    monkeypatch.setitem(ladder_parts.MARKETS, "US", "SPX")
    held = {vuag: week[2:], spx: week[1:]}  #: SPX longer than VUAG: it stands in, from Tuesday
    c = Cell("breakout_20_10", vuag, week[0].day, week[-1].day)
    assert ladder_parts._resolve(c, held.__getitem__) == (
        Cell(c.strategy, spx, week[1].day, c.end),
        week[1:],
        spx,
    )
    cut = Cell("breakout_20_10", AAPL, week[0].day, week[-1].day)  #: SPX, its market, holed
    known, read = {"SPX": frozenset({week[1].day})}, {spx: [week[0], *week[2:]]}
    assert ladder_preflight.holed([cut], lambda line: read.get(line, week), known) == {
        cut: f"AAPL (US): left out, its market SPX's 1 session no source holds "
        f"(the greenkeeper's), the first {week[1].day}"
    }


def test_one_lost_session_is_said_as_one_session() -> None:
    week = _bars(SHAPE)[3:7]  #: Monday 4 to Thursday 7 January 2010
    cut = Cell("breakout_20_10", AAPL, week[0].day, week[-1].day)

    def note(lost: Sequence[Bar]) -> str:
        held, named = [b for b in week if b not in lost], {"AAPL": frozenset(b.day for b in lost)}
        return ladder_preflight.holed([cut], lambda _: held, named)[cut]

    assert "left out, 1 session no source holds" in note(week[1:2])
    assert "left out, 2 sessions no source holds" in note(week[1:3])
