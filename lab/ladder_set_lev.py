"""ladder_set_lev - SET LEV (STR-18): six trend rules, named in `TREND` before any result, on the
leveraged lines the store holds only, judged by set EPON's runner on their own trial count.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import partial
from pathlib import Path

from desk.lines import Line
from lab import ladder_lev_bars, presets, rulebook, variants
from lab.ladder import Plan
from lab.ladder_set_epon import epon, pooled, store

LEV = Plan(
    "LEV",
    "set LEV: does a trend rule earn on a leveraged line the store holds, modelled from its index "
    "fund back to 2000 where the model holds? A modelled day has four prices alike: a stop there "
    "is met at the close only, and no stop is called better than another on those days without it.",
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


def published(name: str) -> str:
    """The row's variant at its published setting, by its name; a published setting that is no
    variant of its row is refused, never dropped (it is named in the card's ending)."""
    spec = rulebook.specs()[name]
    at = tuple(spec.params[places.split("+")[0]][param] for places, param in spec.ranges)
    for one in variants.variants(spec):
        if one.setting == at:
            return one.spec.name
    raise ValueError(f"{name}: its published setting {at} is no variant of its row")


#: Each rule on its own exit, then at its published setting under each of his three stops, each
#: of the 24 a counted trial on LEV's own count (his 12 Dec: "good stops to mitigate drawdown").
TRIED = TREND + tuple(
    f"{published(rule)}|{block}" for rule in TREND for block, _ in presets.STOP_BLOCKS.values()
)


def leveraged(lines: Sequence[Line]) -> tuple[Line, ...]:
    """The lines that make more than their market's daily move, long or inverse (its magnitude)."""
    return tuple(line for line in lines if line.leverage > 1)


def judge(home: Path) -> str:
    """Set LEV on the store's leveraged lines, on the pool."""
    _, pounds, held = store(home)
    make = partial(ladder_lev_bars.reader, home)
    lines = leveraged(held)
    table = epon(home, make(), pounds, lines, rules=TRIED, go=pooled(make), plan=LEV)
    return f"{table}; {ladder_lev_bars.told(home, lines)}"
