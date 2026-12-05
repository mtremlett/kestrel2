"""The rest of the answer key (PLUMB LINE v2, step 2): noise through the whole ladder goes forward
at most 2% of the time; planted edges at a true t of 1, 2, 3 and 4 pass the first rung at their
stated rates, rising with t; a line delisted part way is judged with the rest, never dropped.
Every rung is the real one: no rung's own result is stubbed. The planted rules and the walks are
the kit's (`test_lab_rung_known_answer.py`)."""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping, Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path
from statistics import NormalDist, fmean
from typing import Any

import pytest
from test_lab_ladder import POT, SPY, _door, calibrated_pot  # noqa: F401 - used by name
from test_lab_rung import _walk
from test_lab_rung_known_answer import DAYS, HOLD, SIXTEEN, US, _deep_as, _paid, dearer, plant

from desk import orders_parts
from desk.lines import Line
from desk.orders import Settings
from desk.store import Bar
from lab import cell, ladder, rung
from lab.cell import Cell
from lab.verdict_parts import goes

#: its worlds' figures were calibrated and pinned on POT, so it sizes on that, whatever the desk's
pytestmark = pytest.mark.usefixtures("calibrated_pot")
#: Sets of the breakout on sixteen walks of noise, each set its own register of 16 trials. The
#: plan asks 1,000 cells; there is no nightly tier, so the unit shard holds 160 (about three
#: minutes). At a true false pass of 2%, 160 cells show over 3 a third of the time; at 5%, nine
#: times in ten: this catches a ladder that lets noise through, not the 2% edge itself. The
#: 1,000 were run once, outside the tree, on 26 Nov (`docs/DECISIONS.md`).
SETS = 10
FALSE_PASS = 0.02
#: The planted edge's line is the kit's (`_paid`, its seed's luck left in): 240 holder trades of
#: ten bars each, under 5.5% of noise a bar. The first rung's mean t on it is a straight line in
#: the line's gain a held bar and in the desk's cost rates (half the spread plus the slippage,
#: read from the orders' parts, never copied): FREE at no gain and no costs, PER_GAIN more for
#: each unit of gain, PER_RATE less for each unit of the rates. MEASURED AT THE GAIN, as
#: R-RUNNER-553 had it (27 Nov): 200 seeds the test never uses at each of 20 points, gains of
#: -0.2% to 0.5% a bar at 1, 2 and 4.4 times the rates of 5 Dec, fitted to within 0.08 of every
#: point (`docs/DECISIONS.md`). The test checks the measure: each group's mean t lies within OFF
#: of its own, at the desk's rates and at twice them.
FREE, PER_GAIN, PER_RATE = 1.280, 744.7, 262.2
SEEDS = 80  #: lines a true t
OFF = 0.25  #: the most a group's mean t may lie from its own (R-RUNNER-553)
#: The first rung passes at a t of 2 or over: a true t of T passes as often as a standard normal
#: lies above 2 - T, stated before any run, to within NEAR (about three errors of 80 lines). The
#: 2 is written here, never read from `rung.T_PASS`, so a loosened bar moves the found rates.
STATED = {t: 1 - NormalDist().cdf(2 - t) for t in (1, 2, 3, 4)}  #: the bar, written here
NEAR = 0.15
CUT = date(2023, 6, 30)  #: the delisted line's last bar


@pytest.fixture(scope="module")
def _planted() -> Iterator[None]:
    with pytest.MonkeyPatch.context() as patch:
        plant(patch)
        yield


def _set(home: Path, walks: Mapping[Line, Sequence[Bar]]) -> list[dict[str, Any]]:
    """The breakout through the real ladder on the walks, beside SPY: each line's row."""
    spy = _walk(99, 0, 0, days=DAYS // 2)
    pounds = {bar.day: Decimal("0.8") for bar in spy}
    todo = [Cell("breakout_20_10", line, ladder.START, ladder.END) for line in walks]
    ladder.run(home, _door(dict(walks) | {SPY: spy}), pounds, todo)
    lines = (home / "ladder" / "set1.jsonl").read_text().splitlines()
    return [json.loads(line) for line in lines]


def _noise(n: int) -> dict[Line, Sequence[Bar]]:
    """Set n's sixteen walks of noise, each deep enough to take the desk's trades, so the rungs
    that judge the gains refuse it, never the liquidity rung alone."""
    return {
        line: _deep_as(_walk(1000 + 16 * n + k, 0, 0, days=DAYS // 2)[-2400:])
        for k, line in enumerate(SIXTEEN)
    }


def test_noise_through_the_whole_ladder_goes_forward_at_most_two_in_a_hundred(
    tmp_path: Path,
) -> None:
    rows = [row for n in range(SETS) for row in _set(tmp_path / str(n), _noise(n))]
    assert len(rows) == 16 * SETS and not [r for r in rows if "rungs" not in r], "every cell judged"
    went = sum(map(goes, rows))
    assert went <= FALSE_PASS * len(rows), f"{went} of {len(rows)} noise cells went forward"


def _edge(seed: int, t: int) -> tuple[Bar, ...]:
    """The kit's paid line with its gain set for a true t at the desk's rates as they stand."""
    rates = float(orders_parts.HALF_SPREAD + orders_parts.SLIPPAGE)
    return _paid(seed, (t - FREE + PER_RATE * rates) / PER_GAIN, HOLD)


@pytest.mark.usefixtures("_planted")
@pytest.mark.parametrize("times", [1, 2], ids=["the desk's rates", "doubled"])
def test_planted_edges_pass_the_first_rung_at_their_stated_rates_rising_with_t(
    times: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    dearer(monkeypatch, times)
    passed, means = {}, {}
    for t in STATED:
        judged = []
        for seed in range(100 * t, 100 * t + SEEDS):
            bars = _edge(seed, t)
            c = Cell("holder", US[0], bars[0].day, bars[-1].day)
            pounds = {bar.day: Decimal("0.8") for bar in bars}
            judged.append(rung.judge(cell.run(c, bars), bars, Settings(POT), pounds))
        assert all(v.t is not None for v in judged), "every planted line is judged to a t"
        passed[t] = sum(v.passed for v in judged) / SEEDS
        means[t] = fmean(float(v.t) for v in judged if v.t is not None)
    assert all(abs(means[t] - t) < OFF for t in STATED), f"not the t planted: {means}"
    assert all(abs(passed[t] - STATED[t]) <= NEAR for t in STATED), (passed, STATED)
    rates = [passed[t] for t in sorted(passed)]
    assert all(a < b for a, b in zip(rates, rates[1:], strict=False)), passed


def test_a_line_delisted_part_way_is_judged_with_the_rest_never_dropped(tmp_path: Path) -> None:
    #: survivorship: AMD stops at CUT; its row is judged on what it had, with an answer, and
    #: the rule's last fold (2025) is pooled over the fifteen lines still trading then
    walks = _noise(SETS) | {US[-1]: [bar for bar in _noise(SETS)[US[-1]] if bar.day <= CUT]}
    rows = {row["cell"][1]: row for row in _set(tmp_path, walks)}
    assert set(rows) == {line.symbol for line in SIXTEEN}
    gone = rows[US[-1].symbol]
    assert "error" not in gone and gone["answer"] == "FAIL" and not goes(gone), gone
    assert "trades pooled over 15 lines" in gone["rungs"]["folds"][1].partition("2025: ")[2]
