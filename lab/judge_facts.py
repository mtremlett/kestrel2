"""judge_facts - NO NEW ANSWER ON THE TEN-FUND MIX FOR A RULE WITHOUT ITS OWN FACTS (RB-1159).

The one home of the facts is `RULE_FACTS`: each published rule's own market, fill time and printed
results. A rule the desk already trades on paper is still asked (his 29 Dec soak test)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from lab import judge_final, judge_results, search_door
from lab.judge_holdings import AT_MONTH_ENDS_TAIL
from lab.judge_strategies import THE_FOUR
from lab.universe_parts import BROAD

#: a rule needs all three: its author's market, the fill, the figures ("none printed" is one)
EACH_NEEDS = ("market", "fill", "figures")
RULE_FACTS: dict[str, Mapping[str, str | tuple[str, ...]]] = {
    "connors_double_7": {
        "market": ("SPY",),
        "fill": "close",
        "figures": "Connors and Alvarez 2008, p. 70: 153 trades, 80.4% right, 0.85% a trade",
    },
}
ON_PAPER = (judge_final.Verdict.PASSED.value, judge_final.Verdict.PAPER_TRIAL.value)


def held_back(name: str | None, card: bool, keep: Path | None) -> str | None:
    """Why a catalogue rule's answer may not be made and kept on the mix, or None when the
    question may go on to the prices."""
    if keep is None or card or name is None or name in search_door.names():
        return None
    if name.removesuffix(AT_MONTH_ENDS_TAIL) in THE_FOUR:
        return None
    if judge_results.newest(keep).get(name, {}).get("verdict") in ON_PAPER:
        return None
    facts = RULE_FACTS.get(name, {})
    if lacking := [fact for fact in EACH_NEEDS if not facts.get(fact)]:
        return f"no {', '.join(lacking)} written for it in lab/judge_facts.py"
    mix = [fund for fund, _ in BROAD.values()][:-1]  #: the risky funds, cash held aside
    if set(facts["market"]) != set(mix):
        return f"its own market is {', '.join(facts['market'])}, not the ten-fund mix"
    return None
