"""ladder_limits - WHAT THE LADDER CANNOT PROVE, told above its verdicts (RB-1270).

Each limit is one sentence with its figure and the day it was measured. A limit is told and votes
on nothing; the change that mends one takes it off the list."""

from __future__ import annotations

from math import erfc, sqrt

from lab import judge_rung_market

LIMITS = {
    "survivors only": (
        "Only funds alive today are judged: all 10 of the board's funds were still alive "
        "on 1 January 2027."
    ),
    "easier planted markets": (
        "The planted markets are easier than real ones: 1 fund, plain bell-curve days and "
        "25 years, as read on 1 January 2027."
    ),
    "short histories": (
        "A true edge (yearly Sharpe 1.0) is missed more often over 19 years than over the "
        "25 counted: passed 78% against 91%, measured 1 January 2027."
    ),
    "years already searched": (
        "A rule may be judged on the very years it was found in: only 15 of 154 card rows "
        "said where unseen days begin on 1 January 2027."
    ),
    "no crash history": (
        "A fund with no prices through the named crashes, 2008 included, can never pass: "
        "6 of 6 planted 12-year books were stopped on 1 January 2027."
    ),
    "account size": (
        "The account judged is a million pounds, so the smallest fee (£1.17) never bites, "
        "as read on 1 January 2027."
    ),
    "paper by luck": (
        "Eight in a hundred books of no skill reached a paper trial: 16 of 200, measured "
        "on 1 January 2027."
    ),
}


def told(judged: int) -> list[str]:
    """The page's lines: every limit, then the passes that luck alone would give of `judged`."""
    mark = judge_rung_market.REAL_MONEY
    lucky = judged * erfc(mark / sqrt(2)) / 2  #: one try's chance of standing `mark` errors up
    return [
        "What the ladder cannot prove:",
        *(f"* {sentence}" for sentence in LIMITS.values()),
        f"* At the real-money mark of {mark}, about {lucky:.1f} of the {judged} judged would "
        "pass by luck alone.",
        "",
    ]
