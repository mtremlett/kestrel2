"""search_rule_bonds_agree - F8 OF THE FROZEN STRATEGY LIST.

Shares only when bonds agree: at a month's end, on 12-month gains over SHY's, all in VTI when it
and IEF are both positive, all in IEF when it alone is, otherwise idle; times R10 at every close
(Pitkajarvi, Suominen and Vaittinen 2020)."""

from __future__ import annotations

from datetime import date

import numpy as np

from lab.judge_strategies import KINDS, Grid
from lab.search_sums import FUND, Shares, braked, gains, monthly
from lab.worlds import YEAR


def decide(closes: Grid, days: tuple[date, ...]) -> Shares:
    """A day by fund, the share of the account held after each close."""
    year = gains(closes, YEAR)
    over = year > year[:, -1:]  #: over the cash fund's

    def choose(day: int) -> Shares:
        """One fund whole while bonds are over cash, else nothing."""
        held = np.zeros(KINDS)
        held[FUND["VTI"] if over[day, FUND["VTI"]] else FUND["IEF"]] = over[day, FUND["IEF"]]
        return held

    return braked(closes, monthly(days, YEAR, choose))
