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
    "own market": (
        "Rules written for single shares were judged on a mix of 10 funds, so a refusal there "
        "says little about the author's rule, as read on 1 January 2027."
    ),
    "setting picked": (
        "A variant is judged as if its setting had been the only one tried, and one rule, the "
        "50 and 200 day trend, stood on paper 3 times, as read on 1 January 2027."
    ),
    "marks moved": (
        "The real-money mark was moved 2 times after results were on file, 2.97 to 3.97 to "
        "3.0, and the gold at Christmas strategy's market answer went pass, fail, pass, as "
        "read on 1 January 2027."
    ),
    "paper days": (
        "60 days on paper cannot prove an edge: a true one of yearly Sharpe 1.0 shows a "
        "figure of about 0.5 in them, measured 1 January 2027."
    ),
    "one cost table": (
        "1 London table of costs prices every American fund too, as read on 1 January 2027."
    ),
    "worst years": (
        "The worst stretch of years is kept beside an answer and votes on nothing, and 0 rows "
        "show the years a rule was chosen on beside the years after, as read on 1 January 2027."
    ),
    "search tries": (
        "The ladder does not count how many settings the grid search picked a find from: 0 of "
        "them, as read on 1 January 2027."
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
