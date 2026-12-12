"""Set POWER (O335): the ladder's power curve, on a committed small world (two walks beside a
noise market), every rung the real one; the real run on the store's lines is the set's OUTPUT."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from itertools import pairwise
from pathlib import Path

from test_lab_ladder import AAPL, NOISE, SPY, _door
from test_lab_rung import _walk

from desk.lines import LINES
from lab import cell, ladder, power
from lab.cell import Cell
from lab.power import Control, World

#: the walks moved on to end in 2026, so the folds rung reads its last five whole years
LATER = timedelta(3000)
NVDA = next(line for line in LINES if line.symbol == "NVDA")
BOOK = {
    line: tuple(replace(b, day=b.day + LATER, volume=1_000_000) for b in _walk(seed, 0, days=3100))
    for line, seed in ((AAPL, 11), (NVDA, 12))
}
WORLD = World(
    (AAPL, NVDA), {b.day: Decimal("0.8") for b in NOISE}, lambda: _door(BOOK | {SPY: NOISE})
)
#: the power curve's walks cut to the days its ladder reads (O410): the stress rung's 2020 crash,
#: the rule trading half a year before it, and the folds rung's five whole years, 2021 to 2025
READ = (date(2019, 7, 1), date(2025, 12, 31))
CUT = {line: tuple(b for b in bars if READ[0] <= b.day <= READ[1]) for line, bars in BOOK.items()}
FOLDED = replace(WORLD, real=lambda: _door(CUT | {SPY: NOISE}))


def test_a_sharpe_one_edge_on_the_days_five_folds_need_passes_four_in_five_and_noise_one_in_twenty() -> None:  # noqa: E501 - name fixed by the card  # fmt: skip
    """The retail bars pre-registered (DECISIONS, 6 Dec): an edge calibrated to a yearly Sharpe
    of 1.2, after costs and rungs off, goes forward on at least four seeds in five; the same
    walks with no edge planted, the one thing changed, on at most one in twenty. Each walk holds
    only the days its rungs read (O410): every seed and bar kept, a quarter of the days gone."""
    assert max(map(len, CUT.values())) <= 2400 < min(map(len, BOOK.values())), "cut to the days"
    controls = (
        Control("edge", 1.2, seeds=5, bar=("least", 0.8)),
        Control("noise", None, seeds=20, bar=("most", 0.05)),
    )
    edge, noise = power.curve(FOLDED, controls, lambda _: ladder.run)
    assert abs(edge["realised"] / 1.2 - 1) <= power.WITHIN
    assert edge["met"] and noise["met"] and edge["faults"] == noise["faults"] == 0, (edge, noise)


def test_a_sharpe_one_edge_passes_four_in_five_and_noise_one_in_twenty() -> None:
    """The retail bars at their edges (DECISIONS, 6 Dec): the edge's is met at four seeds in five
    gone forward and missed at three, noise's at one in twenty and missed at two; a FAULT among
    the seeds withholds the bar, never meets it."""
    edge = Control("edge", 1.2, seeds=5, bar=("least", 0.8))
    noise = Control("noise", None, seeds=20, bar=("most", 0.05))

    def met(control: Control, forward: int, faults: int = 0) -> object:
        answers = [("PASS", "none")] * forward + [("FAULT", "fault")] * faults
        return power._row(
            control, 0, None, answers + [("FAIL", "first")] * (control.seeds - len(answers))
        )["met"]

    seen = [met(edge, 4), met(edge, 3), met(noise, 1), met(noise, 2), met(edge, 4, 1)]
    assert seen == [True, False, True, False, None]


def test_a_plant_keeps_each_years_moves_and_pays_its_push_on_the_rules_own_first_days() -> None:
    """Noise keeps each year's whole move, its order the seed's; a push lifts a close only on the
    day a trade the rule makes on those shuffled bars is filled, after that day's open."""
    real = BOOK[AAPL]
    noise, pushed = power.plant(AAPL, real, 7, 0), power.plant(AAPL, real, 7, 0.01)
    ends = {b.day.year: b.close for b in real}
    assert {b.day.year: b.close for b in noise} == ends != {b.day.year: b.close for b in pushed}
    assert noise != power.plant(AAPL, real, 8, 0) and noise == power.plant(AAPL, real, 7, 0)
    trades = cell.run(Cell(power.RULE, AAPL, real[0].day, real[-1].day), noise).trades
    at = {b.day: n for n, b in enumerate(noise)}
    paid = {at[t.bought] + 1 for t in trades}  #: the day each is filled
    move = [b.close / a.close for a, b in pairwise(noise)]
    lifted = {
        t
        for t in range(1, len(real))
        if pushed[t].close / pushed[t - 1].close > move[t - 1] * Decimal("1.0099")
    }
    assert lifted and lifted <= paid
    gap = [
        pushed[t].open / pushed[t - 1].close - noise[t].open / noise[t - 1].close for t in lifted
    ]
    assert max(map(abs, gap)) < Decimal(
        "0.0001"
    )  #: the push is paid after the open, not in its gap


def test_a_delayed_edge_is_lost_to_the_rule_as_its_lag_grows() -> None:
    """The delayed copies land the same pushes earlier: the realised Sharpe, rungs off, falls at
    lag 1 under a fifth of the edge's (each push on the day the rule decides, never paid) and at 5
    and 20 under 75% of it (paid only where a push falls inside the trade before; 70% while a
    trade's gain was booked whole on its sale: marked to each close the lag-20 copy reads 0.715)."""
    seen = [
        power.realised(WORLD, power.planted(WORLD.real, WORLD.lines, push, lag, 0))
        for push, lag in ((0.06, 0), (0.06, 1), (0.06, 5), (0.06, 20))
    ]
    edge, *late = seen
    assert late[0] < 0.2 * edge and max(late) < 0.75 * edge, seen


def test_a_stop_is_named_by_its_answer_and_a_refused_bar_is_withheld_never_met() -> None:
    """A basket the yearly stop held back is 'stop', whatever hard gate is short beside it; a
    FAIL names its gates; a control whose calibration was refused counts as a bar withheld."""
    short = {"first": ["PASS", ""], "folds": ["WEAK", ""], "stress": ["PASS", ""]}
    assert power.held_back({"answer": "STOP", "rungs": short}) == "stop"
    assert power.held_back({"answer": "FAIL", "rungs": short}) == "folds"
    refused = {"control": "edge", "target": 1.2, "bar": ("least", 0.8), "met": None, "refused": "x"}
    assert "SET POWER: 0 of 1 retail bars met (1 withheld)" in power.said([refused], Path("p"))
