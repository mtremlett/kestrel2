"""ladder_set_lev - SET LEV (STR-18): six trend rules, named in `TREND` before any result, on the
leveraged lines the store holds only, judged by set EPON's runner on their own trial count.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from desk.lines import Line
from lab.ladder import Plan
from lab.ladder_set_epon import epon, pooled, store

LEV = Plan(
    "LEV",
    "set LEV: does a trend rule earn on a leveraged line the store holds?",
    "LEV",
    pooled=True,
)
#: Set LEV's family, named before any result (STR-18): the eponymous rules that follow a trend,
#: none that fades one. Adding a rule is a new set. Its trials are its rules times its lines,
#: not the 63,920 of EPON, whose family is every rule on every line.
TREND = (
    "donchian_channel_breakout",
    "faber_tactical",
    "weinstein_stage",
    "keltner_channel_trend",
    "clenow_momentum",
    "minervini_breakout",
)


def leveraged(lines: Sequence[Line]) -> tuple[Line, ...]:
    """The lines that make more than their market's daily move, long or inverse (its magnitude)."""
    return tuple(line for line in lines if line.leverage > 1)


def judge(home: Path) -> str:
    """Set LEV on the store's leveraged lines, on the pool."""
    make, pounds, held = store(home)
    return epon(home, make(), pounds, leveraged(held), rules=TREND, go=pooled(make), plan=LEV)
