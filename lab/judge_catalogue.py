"""judge_catalogue - WHAT A CATALOGUE RULE HOLDS ON THE BOARD'S TEN FUNDS.

A rule of the research book speaks of one line at a time. Given its name and the ten funds' daily
bars (nine risky, the cash fund last), `decided` gives each day's holding in the board's own form:
a ninth of the account in each risky fund the rule is in after that close, nothing in the cash
fund. Whether it is in comes from the rule's own `step`, fed its last answer as `holding`, one bar
at a time, so a day never reads a later one. A rule the funds' daily bars cannot feed is refused.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from desk.store import Bar
from desk.strategy import Timeframe
from lab import ladder_epon, rulebook
from lab.judge_book import FULL
from lab.spec import Holding, Reads


def _refusal(name: str) -> str | None:
    """Why the funds' daily bars cannot feed the rule of that name, or None; an unknown name is
    refused by the rule book."""
    make = rulebook.rule(name)
    spec = rulebook.specs().get(name.partition("[")[0])
    if spec is not None and spec.reads is not Reads.OWN:
        return f"it reads {spec.reads.value} bars, not a fund's own prices"
    if spec is not None and spec.holding is not Holding.NEXT_OPEN:
        return f"it holds only {spec.holding.value.replace('_', ' ')}, never across days"
    if make.declared.bar is not Timeframe.DAILY:
        return "it decides on five-minute bars"
    if ladder_epon._needs_data(make):
        return "it takes data the funds do not give"
    return None


def decided(name: str, funds: Sequence[Sequence[Bar]]) -> NDArray[np.int64]:
    """Each day's holding in basis points of the account, a row a day and a column a fund."""
    if why := _refusal(name):
        raise ValueError(f"the rule {name!r} cannot be judged on the funds: {why}")
    risky = len(funds) - 1
    held = np.zeros((len(funds[0]), len(funds)), dtype=np.int64)
    for fund, bars in enumerate(funds[:risky]):
        rule, was = rulebook.rule(name)(), False
        for day, bar in enumerate(bars):
            was = rule.step(bar, was)
            held[day, fund] = FULL // risky if was else 0
    return held
