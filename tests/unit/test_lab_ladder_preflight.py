"""The set pre-flight: the holes in the lines a cell reads, refused or left out by name."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

import pytest
from test_lab_rung import AAPL, SHAPE, _bars

from desk import lines
from desk.store import Bar
from lab import folds, ladder_parts, ladder_preflight, market
from lab.cell import Cell


def test_a_named_hole_in_the_market_leaves_out_its_cells_never_the_set() -> None:
    week, spy = _bars(SHAPE)[3:7], market.line_for("SPY")
    cut, clear = (Cell("breakout_20_10", AAPL, week[n].day, week[-1].day) for n in (0, 2))
    bars = {spy: [*week[:1], *week[2:]]}  #: SPY, AAPL's market, misses Tuesday 5 January
    read = lambda line: bars.get(line, week)  # noqa: E731 - the door, in one line
    with pytest.raises(folds.Gaps, match=f"SPY has no bar on {week[1].day}, a session of US"):
        ladder_preflight.preflight([cut, clear], read)  #: unnamed: refused
    named = {"SPY": frozenset({week[1].day})}  #: no source holds it: its cell out, the rest judged
    ladder_preflight.preflight([clear], read)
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
