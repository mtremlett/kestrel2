"""judge_facts - WHAT A CATALOGUE RULE MUST HAVE WRITTEN DOWN BEFORE THE MIX MAY ANSWER IT (O890).

The board's ten funds are one mix, bonds and gold among them; a published rule was written for a
market of its own. So before the board asks and keeps an answer for a catalogue rule, its market,
its fill time and its author's printed figures ("none printed" is an answer) are read from
`rule_facts.toml`. A rule lacking one, or whose market is not the mix, is NOT JUDGED: no price is
read and nothing is kept, so it is never a refusal. A rule already trading on paper is asked again
(its trial goes on as a soak test), and so is a question that keeps no answer."""

from __future__ import annotations

import tomllib
from pathlib import Path

from lab import judge_catalogue, judge_final, judge_results, judge_strategies, search_door
from lab.judge_holdings import AT_MONTH_ENDS_TAIL

RULE_FACTS = Path(__file__).with_name("rule_facts.toml")
FACT_KEYS = ("market", "fill", "figures")
MIX = "mix"  #: the market of a rule written for the ten-fund mix itself
TRADING = (judge_final.Verdict.PAPER_TRIAL.value, judge_final.Verdict.PASSED.value)


def held(name: str | None, data: Path | None) -> str | None:
    """The one line said in place of an answer the board may not give on the mix, or None."""
    if name is None or data is None:  #: the four together, or nothing kept
        return None
    plain = name.removesuffix(AT_MONTH_ENDS_TAIL)
    base = plain.split("[")[0]
    if base not in judge_catalogue.fed() or base in judge_strategies.OTHER_FOUR:
        return None
    if name in search_door.names():
        return None
    if judge_results.newest(data).get(name, {}).get("verdict") in TRADING:
        return None
    text = RULE_FACTS.read_text(encoding="utf-8")  # bounded: small file
    facts = tomllib.loads(text).get(base, {})
    if lacking := [fact for fact in FACT_KEYS if not str(facts.get(fact, "")).strip()]:
        return f"{name}: not judged, lacks {', '.join(lacking)} in {RULE_FACTS.name}"
    if facts["market"] != MIX:
        return f"{name}: not judged on the ten-fund mix, its market is {facts['market']}"
    return None
