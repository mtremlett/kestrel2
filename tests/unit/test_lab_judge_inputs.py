"""The reader of one line's units (docs/PLAN.md, PLUMB 2a-i), on planted prices."""

from __future__ import annotations

import numpy as np

from lab import judge_inputs

DAYS = [f"d{i:03d}" for i in range(300)]
CUT = 150


def _planted(seed: int, factor: float, *, one_day: bool = False) -> list[float]:
    """A quiet path (daily moves under 1%) whose close on day CUT is `factor` times the day
    before's, kept from then on, or for that one day only."""
    rng = np.random.default_rng(seed)
    quiet = list(100 * np.cumprod(1 + rng.uniform(-0.01, 0.01, len(DAYS))))
    for day in range(CUT, CUT + 1 if one_day else len(DAYS)):
        quiet[day] *= factor * quiet[CUT - 1] / quiet[CUT]
    return quiet


def test_a_line_of_two_units_or_an_unrecorded_split_is_refused_by_day_and_prices() -> None:
    """Pounds to pence, a day in pence and each unrecorded split are refused in 20 of 20, naming
    the day and both prices; a true 70% fall and a recorded split are fit in 20 of 20."""
    faults = [(100.0, False), (100.0, True), (0.01, False)] + [
        (1 / n, False) for n in judge_inputs.FALSE_SPLITS
    ]
    for seed in range(20):
        for factor, one_day in faults:
            closes = _planted(seed, factor, one_day=one_day)
            got = judge_inputs.refusal(DAYS, closes, {})
            assert got is not None, (factor, one_day, seed)
            assert (got.day, got.before, got.after) == (DAYS[CUT], closes[CUT - 1], closes[CUT])
            assert str(closes[CUT]) in str(got) and DAYS[CUT] in str(got)
        for n in judge_inputs.FALSE_SPLITS:
            assert judge_inputs.refusal(DAYS, _planted(seed, 1 / n), {DAYS[CUT]: n}) is None
        assert judge_inputs.refusal(DAYS, _planted(seed, 0.3), {}) is None
