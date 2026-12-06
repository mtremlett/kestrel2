"""Set POWER (O335): the ladder's power curve, on a committed small world (two walks beside a
noise market), every rung the real one; the real run on the store's lines is the set's OUTPUT."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal

from test_lab_ladder import AAPL, NOISE, SPY, _door
from test_lab_rung import _walk

from desk.lines import LINES
from lab import ladder, power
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


def test_a_sharpe_one_edge_passes_four_in_five_and_noise_one_in_twenty() -> None:
    """The retail bars pre-registered (DECISIONS, 6 Dec): an edge calibrated to a yearly Sharpe
    of 1.2, after costs and rungs off, goes forward on at least four seeds in five; the same
    walks with no edge planted, the one thing changed, on at most one in twenty."""
    controls = (
        Control("edge", 1.2, seeds=5, bar=("least", 0.8)),
        Control("noise", None, seeds=20, bar=("most", 0.05)),
    )
    edge, noise = power.curve(WORLD, controls, lambda _: ladder.run)
    assert abs(edge["realised"] / 1.2 - 1) <= power.WITHIN
    assert edge["met"] and noise["met"] and edge["faults"] == noise["faults"] == 0, (edge, noise)


def test_a_plant_keeps_each_years_moves_and_pays_its_push_only_inside_a_day_after_a_breakout() -> (
    None
):
    """Noise keeps each year's whole move and its spread, its order the seed's; a push lifts a
    close only on the day after a breakout of those closes, between that day's open and close."""
    real = BOOK[AAPL]
    noise, pushed = power.plant(real, 7, 0), power.plant(real, 7, 0.01)
    ends = {b.day.year: b.close for b in real}
    assert {b.day.year: b.close for b in noise} == ends != {b.day.year: b.close for b in pushed}
    assert noise != power.plant(real, 8, 0) and noise == power.plant(real, 7, 0)
    lifted = [
        t
        for t in range(1, len(real))
        if pushed[t].close / pushed[t - 1].close
        > Decimal("1.0099") * noise[t].close / noise[t - 1].close
    ]
    closes = [b.close for b in noise]
    assert lifted and all(closes[t - 1] >= max(closes[t - 21 : t - 1]) for t in lifted)  #: 4 places
    gap = [
        pushed[t].open / pushed[t - 1].close - noise[t].open / noise[t - 1].close for t in lifted
    ]
    assert max(map(abs, gap)) < Decimal(
        "0.0001"
    )  #: the push is paid after the open, not in its gap
