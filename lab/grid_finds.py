"""grid_finds - WHICH SETTING OF A SEARCH IS A FIND: the centre of a plateau on the years that
picked it, earning again on later years with the desk's least trades (RB-827, canon B6).

The plateau rule (`lab/plateau.py`) names the centre; this judge adds only the later years: the
same setting must pass the first rung there on at least MIN_TRADES trades, or the search has
nothing to send on. A lone spike, a plateau whose later years fail, are thin or were never
tried is REFUSED with its reason. On bars under an hour the find is only a LEAD. No pass mark,
luck line or plateau depth lives here: they are the rung's and the plateau's.
"""

from __future__ import annotations

import enum
from collections.abc import Mapping
from dataclasses import dataclass

from lab import plateau
from lab.plateau import Grid, Setting
from lab.rung import Answer, Verdict

#: The bars the desk reads, by every name a caller gives them: True where an hour or longer.
HOUR_OR_LONGER = {
    "daily": True,
    "1d": True,
    "1h": True,
    "hourly": True,
    "five-minute": False,
    "5m": False,
    "15m": False,
    "30m": False,
}


class Kind(enum.Enum):
    """What a search handed on: a find, a lead only, or nothing."""

    FIND = "find"
    LEAD = "lead"
    REFUSED = "refused"


@dataclass(frozen=True)
class Found:
    """The judge's answer: its kind, the setting named (none if no plateau) and the reason."""

    kind: Kind
    setting: Setting | None
    reason: str


def judge(
    grid: Grid,
    picking: Mapping[Setting, Verdict],
    later: Mapping[Setting, Verdict],
    timeframe: str,
) -> Found:
    """The grid's one find, lead or refusal; a timeframe the desk does not read is refused."""
    if timeframe not in HOUR_OR_LONGER:
        raise ValueError(f"{timeframe!r}: not a timeframe the desk reads: {sorted(HOUR_OR_LONGER)}")
    centre = plateau.choose(grid, picking)
    if not centre.passed:
        return Found(Kind.REFUSED, None, f"no plateau: the best is {centre.depth} deep")
    setting = centre.setting
    if setting not in later:
        return Found(Kind.REFUSED, setting, f"{setting} was never tried on later years")
    unseen = later[setting]
    if unseen.answer is Answer.THIN:
        return Found(Kind.REFUSED, setting, f"{setting} made {len(unseen.trades)} trades later")
    if not unseen.passed:
        return Found(Kind.REFUSED, setting, f"{setting} failed on later years")
    kind = Kind.FIND if HOUR_OR_LONGER[timeframe] else Kind.LEAD
    return Found(kind, setting, f"{setting} {centre.depth} deep and earns on later years")
