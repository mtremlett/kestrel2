"""search_rule_mix_control - F3 OF THE FROZEN STRATEGY LIST.

Shares, bonds and gold, held smaller when rough: at a month's end 50% VTI, 30% IEF and 20% GLD,
times min(1, 7% / the swing of that mix over the last 11 daily changes), the rest idle (Boyd and
others 2026, sections 2.3 and 3)."""

from __future__ import annotations

from datetime import date

import numpy as np

from lab.judge_strategies import KINDS, Grid
from lab.search_sums import FUND, Shares, covariance, gains, mix_swing, monthly

CONTROL_MIX = {"VTI": 0.5, "IEF": 0.3, "GLD": 0.2}
CONTROL_SWING, CONTROL_LOOK = 0.07, 11  #: a year; daily changes


def decide(closes: Grid, days: tuple[date, ...]) -> Shares:
    """A day by fund, the share of the account held after each close."""
    mix = np.zeros(KINDS)
    mix[[FUND[fund] for fund in CONTROL_MIX]] = list(CONTROL_MIX.values())
    swing = mix_swing(np.tile(mix, (len(days), 1)), covariance(gains(closes, 1), CONTROL_LOOK))
    cut = CONTROL_SWING / np.maximum(swing, CONTROL_SWING)
    return monthly(days, CONTROL_LOOK, lambda day: mix * cut[day])
