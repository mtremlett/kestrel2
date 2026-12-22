"""search_rule_trend_speeds - F6 OF THE FROZEN STRATEGY LIST.

Trend at three speeds, the whole book at 10% risk: at a month's end each of the nine risky funds
scores the share of its 21-, 63- and 252-session gains that beat SHY's, and weighs score over own
swing; the weights are scaled together to a 10% swing for the book, then cut alike if they pass the
whole account (Hurst, Ooi and Pedersen 2017; the swing and covariance, with a 60-day centre of
mass, Moskowitz, Ooi and Pedersen 2012)."""

from __future__ import annotations

from datetime import date

import numpy as np

from lab.judge_strategies import KINDS, RISKY, Grid
from lab.search_sums import (
    Shares,
    centre_of_mass,
    fading_covariance,
    gains,
    mix_swing,
    monthly,
    swings,
)

SPEEDS = (21, 63, 252)  #: sessions; the longest is the first look
SPEEDS_SWING, SPEEDS_CENTRE = 0.10, 60  #: the book's a year; sessions


def decide(closes: Grid, days: tuple[date, ...]) -> Shares:
    """A day by fund, the share of the account held after each close."""
    looks = [gains(closes, sessions) for sessions in SPEEDS]
    score = np.mean([look > look[:, -1:] for look in looks], axis=0)
    risk = fading_covariance(gains(closes, 1), centre_of_mass(SPEEDS_CENTRE))
    swing = swings(risk)

    def choose(day: int) -> Shares:
        """Score over swing, brought to the book's swing or to the whole account if that is less;
        a fund with no score is not asked its swing."""
        held, up = np.zeros(KINDS), np.flatnonzero(score[day, :RISKY])
        if not up.size:
            return held
        held[up] = score[day, up] / swing[day, up]
        book = mix_swing(held[None], risk[day][None])[0]
        return np.asarray(held / max(book / SPEEDS_SWING, held.sum()))

    return monthly(days, SPEEDS[-1], choose)
