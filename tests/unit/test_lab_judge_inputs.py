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
    scale = factor * quiet[CUT - 1] / quiet[CUT]  #: read once: the day's own price is moved by it
    for day in range(CUT, CUT + 1 if one_day else len(DAYS)):
        quiet[day] *= scale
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


def test_every_split_is_set_against_the_record_and_a_true_fall_on_it_goes_on() -> None:
    """RB-1061: an 8 for 1, a 3 for 2 and a ten-to-one consolidation nobody recorded are named and
    wait to be checked, in 20 of 20; on record they are fit. A true fall of 49.5% is the size of a 2
    for 1 and waits too, not refused for good: confirmed as the market's own it goes on, and a day
    confirmed excuses no other day. Falls of 28% and 70% and a rise of 40% are nobody's split."""
    named = {
        1 / 8: (8, "8-for-1 split"),
        2 / 3: (1.5, "3-for-2 split"),
        10.0: (0.1, "1-for-10 consolidation"),
        0.505: (2, "2-for-1 split"),
    }
    for seed in range(20):
        for factor, (shares, words) in named.items():
            closes = _planted(seed, factor)
            got = judge_inputs.refusal(DAYS, closes, {})
            assert got is not None and got.day == DAYS[CUT], (factor, seed)
            assert words in got.why and "waits to be checked" in got.why, got.why
            assert judge_inputs.refusal(DAYS, closes, {DAYS[CUT]: shares}) is None
            assert judge_inputs.refusal(DAYS, closes, {}, {DAYS[CUT]: closes[CUT]}) is None
            for other in ({DAYS[CUT + 1]: closes[CUT + 1]}, {DAYS[CUT]: closes[CUT] / 2}):
                assert judge_inputs.refusal(DAYS, closes, {}, other) is not None, "another's record"
            assert judge_inputs.refusal(DAYS, closes, {}, units_alone=True) is None
        for factor in (0.72, 0.3, 1.4):
            assert judge_inputs.refusal(DAYS, _planted(seed, factor), {}) is None, factor


def test_a_young_a_holed_and_an_adjusted_line_are_each_said_by_name_and_the_rest_are_fit() -> None:
    """On 400 sessions: a six-month line is too young, five missing sessions are named, adjusted
    prices for a traded figure are refused, and the rest are fit, in 20 of 20."""
    sessions = [f"s{i:03d}" for i in range(400)]
    first = sessions[300]
    traded = judge_inputs.Basis.TRADED
    for seed in range(20):
        rng = np.random.default_rng(seed)
        gone = sorted(int(i) for i in rng.choice(np.arange(10, 399), 5, replace=False))
        lines = {
            "OLD": (traded, sessions),
            "YOUNG": (traded, sessions[174:]),
            "HOLED": (traded, [s for i, s in enumerate(sessions) if i not in gone]),
            "NEWEST": (traded, sessions[:-1]),
            "ADJ": (judge_inputs.Basis.ADJUSTED, sessions),
            "FIT": (traded, sessions[int(rng.integers(0, 48)) :]),
        }
        got = judge_inputs.read_lines(lines, sessions, first, traded)
        assert got.fit == ("OLD", "FIT") and got.count == 4
        why = {left.line: left for left in got.left}
        assert "too young" in why["YOUNG"].why and why["YOUNG"].missing == ()
        assert why["HOLED"].missing == tuple(sessions[i] for i in gone)
        assert why["NEWEST"].missing == (sessions[-1],)
        assert "adjusted prices offered" in why["ADJ"].why
