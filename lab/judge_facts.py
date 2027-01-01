"""judge_facts - WHAT A CATALOGUE RULE MUST HAVE WRITTEN DOWN BEFORE THE MIX MAY ANSWER IT (O890).

The board's ten funds are one mix, bonds and gold among them; a published rule was written for a
market of its own. So before the board asks and keeps an answer for a catalogue rule, its market,
its fill time and its author's printed figures ("none printed" is an answer) are read from
`RULE_FACTS`. A rule lacking one, or whose market is not the mix, is NOT JUDGED: no price is
read and nothing is kept, so it is never a refusal. A question that keeps no answer is asked as
before.

A rule already on paper without them goes on as a SOAK TEST of the desk (O891): it is asked again
and its tickets go, but each answer and ticket says UNPROVEN and none of its answers is a pass."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from lab import (
    card_board,
    judge_catalogue,
    judge_final,
    judge_results,
    judge_strategies,
    search_door,
)
from lab.judge_final import Verdict
from lab.judge_holdings import AT_MONTH_ENDS_TAIL

FACT_KEYS = ("market", "fill", "figures")
MIX = "mix"  #: the market of a rule written for the ten-fund mix itself
#: a rule -> its own market ("mix" when its source names the mix), when it fills, and what its
#: author printed, or "none printed"
RULE_FACTS: Mapping[str, Mapping[str, str]] = {
    "connors_double_7": {
        "market": "SPY",
        "fill": "at the close",
        "figures": "153 trades, 80.4 in 100 winners, 0.85% a trade, 122.36 points, 1993-2007"
        " (Connors and Alvarez 2008, page 70)",
    },
    "faber_tactical": {
        "market": "the S&P 500, a bar a month",
        "fill": "at the close",
        "figures": "10.18% a year, a deepest fall of 50.29%, about 70% of the time in the market,"
        " 1901 to 2012 (Faber, February 2013 update)",
    },
    "connors_rsi2": {
        "market": "SPY",
        "fill": "at the close",
        "figures": "116 trades, 81 in 100 winners, 0.79% a trade, a fall of 7.0%, January 1993"
        " to 2008 (Empirica Lab's replication, not the authors' own)",
    },
    "trend_50_200": {
        "market": "the S&P 500",
        "fill": "at the close",
        "figures": "11 signals, one loser (90.9 in 100 winners), 8.48% a year, a fall of around"
        " 20%, 75% of the time in the market, 1991 to 2015 (Arthur Hill, StockCharts,"
        " June 2016; he states no fill: at the close is ours)",
    },
    "rsi2_pullback": {
        "market": "the S&P 500",
        "fill": "at the close",
        "figures": "95 trades, 85 in 100 winners, 0.88% a trade, 6.8% a year, a fall of 14.2%,"
        " 5.8% of the time in the market, 1989 to 2011 (TraderMarkus, a replication;"
        " no fill named: at the close is ours)",
    },
    "supertrend_10_3": {
        "market": "the S&P 500",
        "fill": "at the next day's close",
        "figures": "131 trades, 50.4 in 100 winners, 1.11% a trade, a fall of 38.7%, 1994 to"
        " 2024 (counted from TraderMarkus's list of trades, a replication)",
    },
    "bollinger_pullback": {
        "market": "gold",
        "fill": "at the next day's close",
        "figures": "31 trades, 64.5 in 100 winners, 0.49% a trade, a fall of 15.6%, 2010 to"
        " September 2016 (counted from TraderMarkus's list of trades, a replication)",
    },
    "donchian_channel_breakout": {
        "market": "gold",
        "fill": "at the next day's close",
        "figures": "27 trades, 40.7 in 100 winners, 0.37% a trade, 2010 to September 2016"
        " (counted from TraderMarkus's list of trades, a replication)",
    },
}
SOAK_SAID = "; UNPROVEN: a soak test of the desk and no evidence"  #: said on each answer and ticket
OWN_FACTS = "its own facts"  #: what a rule every rung passed is still short of


def _base(name: str) -> str:
    """The rule a name is a setting or a month-end form of."""
    return name.removesuffix(AT_MONTH_ENDS_TAIL).split("[")[0]


def _lacks(name: str) -> str | None:
    """Why a rule's own facts do not let its answer stand as evidence, or None. A card is judged on
    its own funds, never on the mix, so its market need only be named. A frozen search rule, written
    for the mix, needs none: THE ONE EXEMPTION, the gate's (`held`) and the soak test's alike."""
    if name in search_door.names():
        return None
    facts = RULE_FACTS.get(_base(name), {})
    if lacking := [fact for fact in FACT_KEYS if not facts.get(fact, "").strip()]:
        return f"not judged, lacks {', '.join(lacking)} in judge_facts.RULE_FACTS"
    if facts["market"] != MIX and name not in card_board.names():
        return f"not judged on the ten-fund mix, its market is {facts['market']}"
    return None


def soak(name: str, data: Path | None) -> bool:
    """Whether the name trades on paper as a soak test alone: its newest answer kept by a proven
    ladder lets it trade, and its own facts are not whole. A card passed on its own funds is
    no soak test; one on paper trial is. The board's first four are asked without their facts, so
    each is one from the first ask, nothing yet kept: a second ask says what the first did."""
    if data is None or _lacks(name) is None:
        return False
    if _base(name) in judge_strategies.THE_FOUR:
        return True
    rows = (r for f in (judge_final.VERDICTS, judge_results.RESULTS) for r in _rows(data / f))
    said = [v for who, v in rows if who == name and v != Verdict.UNPROVEN.value]
    if not said or said[-1] == Verdict.REFUSED.value:
        return False
    return said[-1] == Verdict.PAPER_TRIAL.value or name not in card_board.names()


def _rows(path: Path) -> list[tuple[str, str]]:
    """Each kept answer's strategy and verdict, oldest first."""
    return [(str(row["strategy"]), str(row["verdict"])) for row in judge_final._rows(path)]


def capped(got: judge_final.Final | None) -> judge_final.Final | None:
    """A soak test's answer: a pass is a paper trial, any other as it was; no size is moved."""
    if got is None or got.verdict is not Verdict.PASSED:
        return got
    return got._replace(verdict=Verdict.PAPER_TRIAL)


def mark(soaked: bool) -> dict[str, object]:
    """What a soak test's kept answer and kept order say beside their figures; nothing of others."""
    return {"evidence": Verdict.UNPROVEN.name} if soaked else {}


def no_look(name: str, data: Path) -> None:
    """Refuse a soak test its one look at the last year (ValueError), before the look is spent."""
    if soak(name, data):
        raise ValueError(name + SOAK_SAID)


def held(name: str | None, data: Path | None) -> str | None:
    """The one line said in place of an answer the board may not give on the mix, or None."""
    if name is None or data is None:  #: the four together, or nothing kept
        return None
    if _base(name) not in judge_catalogue.fed():
        return None
    why = _lacks(name)
    return None if why is None or soak(name, data) else f"{name}: {why}"
