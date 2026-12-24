"""judge_rung_crash - the crash rung of the new ladder: each named crash may cost at most 20% of the
account's close before it, or of a higher close inside it (his 18 and 22 Dec), at any size it
trades, read on the account's own book; a fall that ended before the crash is never its. A crash it
was not trading through is untested, never survived. Its column is frozen in `sided()`."""

from __future__ import annotations

from enum import Enum

import numpy as np

from lab import judge_book, judge_crash
from lab.judge_rung import Answer, Sided

MOST_COST = 0.20  #: the most a named crash may cost, of what the account held; it never moves
CAPITAL_GIVEN = 1_000_000  #: pence given to a planted strategy
DAYS, FIRST, LAST, TRADING_FROM, HISTORY = 200, 60, 90, 10, 25
#: the planted strategies: (what the crash costs of the capital given, the day it began)
CRASH_KINDS = {"crash-25": (0.25, FIRST), "crash-15": (0.15, FIRST), "crash-untested": (0.25, 5)}


class Verdict(Enum):
    """What the crash rung says of a strategy."""

    SURVIVED = "survived"
    FAILED = "failed"
    UNTESTED = "untested"


def read(book: judge_book.Book, capital: int, crashes: list[judge_crash.Crash]) -> Verdict:
    """Failed when any crash tested fell over the limit from the close before it, or a higher one
    inside it; else untested when any could not be traded through (or none named); else survived."""
    got = judge_crash.falls(book, capital, crashes, TRADING_FROM, HISTORY)
    spans = {c.name: c for c in crashes}
    if any(
        isinstance(f, judge_crash.Fall) and _from_peak(book, capital, spans[f.name]) > MOST_COST
        for f in got
    ):
        return Verdict.FAILED
    if not got or any(isinstance(f, judge_crash.Untested) for f in got):
        return Verdict.UNTESTED
    return Verdict.SURVIVED


def _from_peak(book: judge_book.Book, capital: int, crash: judge_crash.Crash) -> float:
    """The crash's worst drop from the close before it, or a higher close inside it, as
    `judge_crash.falls` reads it (his 22 Dec), as a share of that close: once the account stands
    under the capital given, a stricter base than it, never a looser one (his 16 Nov; RB-655)."""
    peak, worst = book.equity[crash.first - 1] if crash.first else capital, 0.0
    for close in book.equity[crash.first : crash.last + 1]:
        peak = max(peak, close)
        worst = max(worst, (peak - close) / peak if peak > 0 else 1.0)
    return worst


def planted(seed: int, kind: str, size: float) -> judge_book.Book:
    """An account of `size` of the capital in the market: small seeded steps, then a straight fall
    over the crash days that costs the kind's share of the whole capital, whatever the size (the
    market fell the more the smaller the size). `crash-untested` begins before trading."""
    cost, begins = CRASH_KINDS[kind]
    market = np.cumsum(np.random.default_rng(seed).integers(-500, 500, DAYS)).astype(np.float64)
    market[begins:] -= np.append(np.linspace(0, 1, LAST - begins + 1), np.ones(DAYS - LAST - 1)) * (
        cost * CAPITAL_GIVEN / size
    )
    equity = CAPITAL_GIVEN + np.round(size * market).astype(np.int64)
    return judge_book.Book(tuple(equity.tolist()), np.zeros(DAYS))


def crash_of(kind: str) -> judge_crash.Crash:
    """The one named crash of a planted kind."""
    return judge_crash.Crash("planted", CRASH_KINDS[kind][1], LAST)


def passes(kind: str, seeds: range, size: float) -> int:
    """How many books of `seeds` of a planted kind the rung says survived."""
    crash = crash_of(kind)
    return sum(
        read(planted(s, kind, size), CAPITAL_GIVEN, [crash]) is Verdict.SURVIVED for s in seeds
    )


def sided() -> Sided:
    """This rung's column, fixed beforehand: a crash of 25% fails and one never traded through is
    untested, never survived, in every one of 20; one of 15% survives in every one."""
    answers = {k: Answer(k == "crash-15", 1.0, 20) for k in CRASH_KINDS}
    return Sided("crash", ((("limit", MOST_COST),), answers), {})
