"""judge_inputs - IS A LINE'S DAILY PRICE ONE UNIT, IS ITS HISTORY THERE (PLUMB 2a-i, 2b-i).

A line whose prices turn from pounds to pence, or sit one day in pence, or fall by a split nobody
recorded, scores a lie (13 Dec: the London Stock Exchange Group, -4.70 standard errors on its pence
days, 0.15 on mended ones). `refusal` reads one line's closes and its recorded splits and names
the first day, and the two prices, that cannot be one unit: a jump within 2% of a split of
`FALSE_SPLITS`, up or down, that no record explains waits to be checked, and goes on once its split
or its true move is on record (RB-1061). Any other jump under 20 times (a 7 for 2, or a split on a
day the market itself moved over 2%) is not asked about, for true falls are of those sizes too;
`read_lines` says each line too young (under 252 sessions before its first judged day), holed (each
missing session named, never filled) or on the wrong price basis, leaves each out by name and
counts it; it knows nothing of the ladder."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum

import numpy as np

UNIT_JUMP = 20  #: an overnight move of this many times, up or down, is two units
#: the shares for one a fall can be mistaken for, or, turned over, a rise: 3 for 2 and 5 for 2 too
FALSE_SPLITS = (1.5, 2, 2.5, *range(3, UNIT_JUMP))
MIN_SESSIONS = 252  #: sessions a line needs before its first judged day
PAID_OUT = 1 / 3  #: dividends added back lower an old close, never under this part of the record's
WITHIN = 0.02  #: how near a split's price ratio a move must be to count as that split
NO_JUMP = 1.45  #: under the reach of a 3 for 2, up or down: a smaller move is nobody's split


@dataclass(frozen=True)
class Refusal:
    """The line is not fit: the day, the two closes either side of it, and why."""

    day: str
    before: float
    after: float
    why: str

    def __str__(self) -> str:
        """The refusal in words, with the day and both prices."""
        return f"{self.day}: {self.before} to {self.after}, {self.why}"


def _near(move: float, ratio: float) -> bool:
    """Whether a price move is within WITHIN of a split's price ratio."""
    return abs(move / ratio - 1) <= WITHIN


def _confirmed(close: float, recorded: float | None) -> bool:
    """Whether a day's close is the one its true move was recorded at, as the desk's store asks; one
    with its dividends added back stands under it."""
    return recorded is not None and recorded * PAID_OUT <= close <= recorded * (1 + 1e-4)


def _split(move: float) -> str:
    """The split or consolidation a move is the size of, in words, or nothing."""
    for shares in FALSE_SPLITS:
        many, one = (int(2 * shares), 2) if shares % 1 else (int(shares), 1)
        if _near(move, 1 / shares):
            return f"a {many}-for-{one} split"
        if _near(move, shares):
            return f"a {one}-for-{many} consolidation"
    return ""


def refusal(
    days: Sequence[str],
    closes: Sequence[float],
    splits: Mapping[str, float],
    real: Mapping[str, float] | None = None,
    units_alone: bool = False,
) -> Refusal | None:
    """The first day the line's closes cannot be one unit, or None when it is fit.

    `splits` maps a day to the shares gained for one held (2 is two-for-one, 0.1 a ten-to-one
    consolidation) and explains a move on that day to its price ratio; `real` maps the day of
    a move confirmed as the market's own to the close it was recorded at; none of 20 times or more
    is. Any such, or any other within 2% of a split of `FALSE_SPLITS` either way, is refused; the
    second waits to be checked, and `units_alone` asks of the first only."""
    if len(days) != len(closes):
        raise ValueError(f"{len(days)} days but {len(closes)} closes")
    price = np.asarray(closes, dtype=np.float64)
    with np.errstate(divide="ignore", invalid="ignore"):
        moves = price[1:] / price[:-1]
    looked = ~((moves > 1 / NO_JUMP) & (moves < NO_JUMP))  # the few days worth a look
    for k in np.flatnonzero(looked):
        day, before, after = days[k + 1], closes[k], closes[k + 1]
        move = after / before
        recorded = splits.get(day)
        if recorded is not None and _near(move, 1 / recorded):
            continue
        if move >= UNIT_JUMP or move <= 1 / UNIT_JUMP:
            return Refusal(day, before, after, f"a move of {move:g} times is two units")
        if units_alone or _confirmed(after, (real or {}).get(day)):
            continue
        if size := _split(move):
            why = f"{size} nobody recorded, or a true move: it waits to be checked"
            return Refusal(day, before, after, why)
    return None


class Basis(Enum):
    """Which prices a series holds: what traded, or what a later split or dividend has mended."""

    TRADED = "traded"
    ADJUSTED = "adjusted"


@dataclass(frozen=True)
class Left:
    """A line left out of the figure, and why, in words; `missing` is each session it lacks."""

    line: str
    why: str
    missing: tuple[str, ...] = ()


@dataclass(frozen=True)
class Reading:
    """The lines that are fit and each line left out; `count` is how many were left out."""

    fit: tuple[str, ...]
    left: tuple[Left, ...]

    @property
    def count(self) -> int:
        """How many lines were left out."""
        return len(self.left)


def _left(
    line: str,
    have: Basis,
    days: Sequence[str],
    sessions: Sequence[str],
    first_judged: str,
    wanted: Basis,
) -> Left | None:
    """Why one line is left out, or None when it is fit; a line is judged on its own alone."""
    if have is not wanted:
        return Left(line, f"{have.value} prices offered for a figure from {wanted.value} prices")
    held = set(days)
    start = min(days)
    missing = tuple(s for s in sessions if start <= s and s not in held)
    before = sum(1 for s in sessions if s < first_judged and s in held)
    if before < MIN_SESSIONS:
        why = f"too young: {before} sessions before {first_judged}, needs {MIN_SESSIONS}"
        return Left(line, f"{why}, {len(missing)} missing" if missing else why, missing)
    if missing:
        return Left(line, f"{len(missing)} sessions missing", missing)
    return None


def read_lines(
    lines: Mapping[str, tuple[Basis, Sequence[str]]],
    sessions: Sequence[str],
    first_judged: str,
    wanted: Basis,
) -> Reading:
    """Each line's days read against the market's `sessions` (the newest included), in order.

    A line is left out, named, when it is on another basis than `wanted`, has under 252 days
    before `first_judged`, or lacks a session from its first day to the newest; a hole holds back
    its own line alone, and no missing session is filled."""
    fit: list[str] = []
    left: list[Left] = []
    for line, (have, days) in lines.items():
        out = (
            _left(line, have, days, sessions, first_judged, wanted)
            if days
            else Left(line, "no days")
        )
        if out is None:
            fit.append(line)
        else:
            left.append(out)
    return Reading(tuple(fit), tuple(left))
