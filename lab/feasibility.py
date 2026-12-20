"""feasibility - BEFORE A-GATE PAPER: how many strategies the new ladder has passed, and whether
what they made, after every cost, could reach the A-GATE's percent a day (NS-04, AG-01, O233).

THE COUNT. Read from the new ladder's saved verdicts alone (`VERDICTS`, one row a judgement:
`strategy`, `verdict`, `judged`); nothing the old ladder wrote is read (his order of 13 Dec).
A strategy counts once, by its newest row, and only when that says passed: never a paper trial
or a refusal. No file, none passed. Three reviewed ones are asked before paper (`NEEDED`).

THE NUMBER (his ruling O233, 4 Dec: "measure each strategy by its percentage return"). Each
passed rule is given with the pounds it made after every cost over a number of trading days
and the capital it used (measured facts of its tape, never a guess here). Its percent a day is
that as a percent of its capital over those days, so its figure follows the capital. The
set's number is the desk's: each rule's pounds a day, summed once each, as a percent of the
desk's one `CAPITAL` (a percent of a smaller capital is never summed as the desk's). Rules
that earn on the same days are one bet, so the sum is the most the set can say. FEASIBLE only
with three passed rules and the summed pounds a day, exact, at `POUNDS_A_DAY` (pounds with pounds,
no last digit lost; `TARGET` is its percent, for the figure shown); else it says which is short.

THE COMMAND. `python -m lab.feasibility` prints the count on one line; its pounds a day are not
measured until records are given. A passed strategy counts toward the three only once its blind
review is recorded (R-RUNNER-40): the `.reviewed` file beside the verdicts, one line a cleared
strategy, then the review's PR or record id.
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from desk.command import CAPITAL
from lab.judge_final import Verdict
from lab.ladder_table import NL

NEEDED = 3  #: ladder-passed rules asked before A-GATE paper
VERDICTS = Path("judge", "verdicts.jsonl")  #: the new ladder's, under KESTREL2_DATA
POUNDS_A_DAY = Decimal(100)  #: the A-GATE's average net pounds a day (AG-01)
TARGET = POUNDS_A_DAY / CAPITAL * 100  #: the same as a percent a day of the desk's capital


@dataclass(frozen=True)
class Earned:
    """One passed rule's record: net pounds after every cost over `days` trading days,
    on the `capital` in pounds it used."""

    rule: str
    pounds: Decimal
    days: int
    capital: Decimal

    def __post_init__(self) -> None:
        """Refuse a record over no days or on no capital."""
        if self.days <= 0:
            raise ValueError(f"{self.rule}: days must be above nothing, got {self.days}")
        if self.capital <= 0:
            raise ValueError(f"{self.rule}: capital must be above nothing, got {self.capital}")

    @property
    def per_day(self) -> Decimal:
        """Net return a day over its days, as a percent of the capital it used."""
        return self.pounds / self.days / self.capital * 100


@dataclass(frozen=True)
class Feasibility:
    """The count of passed rules, the desk's percent a day, and what is short of the ask."""

    passed: tuple[str, ...]  #: the ladder-passed rules, each once, in the order met
    per_day: Decimal  #: their summed net pounds a day, as a percent a day of `CAPITAL`
    short: tuple[str, ...]  #: what is missing, in words; empty when feasible

    @property
    def feasible(self) -> bool:
        """Nothing is short: the count and the percent a day both stand."""
        return not self.short


def measure(passed: tuple[str, ...], earned: Sequence[Earned]) -> Feasibility:
    """The count of the passed rules and the number from the passed rules' records.

    A record for a rule the ladder has not passed, or two for one rule, is refused: the sum
    would count what the ladder never cleared, or count a rule twice."""
    names = [one.rule for one in earned]
    if stray := sorted(set(names) - set(passed)):
        raise ValueError(f"records for rules the ladder has not passed: {', '.join(stray)}")
    if len(set(names)) != len(names):
        raise ValueError(f"two records for one rule among: {', '.join(names)}")
    pounds = sum((Fraction(one.pounds) / one.days for one in earned), Fraction(0))
    per_day = Decimal(pounds.numerator) / pounds.denominator / CAPITAL * 100
    short: list[str] = []
    if len(passed) < NEEDED:
        short.append(f"{len(passed)} rules passed, {NEEDED} asked")
    if pounds < POUNDS_A_DAY:
        short.append(f"{per_day:.4f}% a day, {TARGET:.4f}% asked")
    return Feasibility(passed, per_day, tuple(short))


def reviewed(path: Path) -> frozenset[str]:
    """The rules a blind review cleared, from a `.reviewed` file; none without one.
    A line naming a rule without its review's id is refused, naming the file and the line."""
    if not path.exists():
        return frozenset()
    rules: set[str] = set()
    with path.open(encoding="utf-8-sig") as lines:  # a mark Windows writes first is no rule's
        for number, text in enumerate(lines, 1):
            if words := text.split():
                if len(words) < 2:
                    raise ValueError(f"{path}:{number}: a rule with no review id: {text!r}")
                rules.add(words[0])
    return frozenset(rules)


def _say(head: str, passed: Sequence[str], cleared: frozenset[str], named: Sequence[str]) -> str:
    """The one line: the passed rules `named`, the reviewed ones counted against `NEEDED`."""
    counted = [rule for rule in passed if rule in cleared]
    owed = [rule for rule in passed if rule not in cleared]
    review = f"reviewed: {', '.join(counted) or 'none'}; owed: {', '.join(owed) or 'none'}"
    count = f"{len(counted)} of {NEEDED} asked ({review})"
    return f"{head}: {', '.join(named) or 'none'} passed, {count}, pounds a day not measured{NL}"


def passed_strategies(path: Path) -> tuple[str, ...]:
    """The strategies whose newest saved verdict is a full pass, in the order first judged."""
    if not path.exists():
        return ()
    newest: dict[str, str] = {}
    with path.open(encoding="utf-8") as lines:
        for text in lines:
            row = json.loads(text)
            newest[row["strategy"]] = Verdict(row["verdict"]).value
    return tuple(name for name, said in newest.items() if said == Verdict.PASSED.value)


def main(env: Mapping[str, str], argv: Sequence[str]) -> int:
    """The command: the passed strategies and the reviewed ones' count against `NEEDED`, on one
    line; 2 when given an argument, as it takes none."""
    if argv:
        sys.stderr.write(f"takes no argument, got: {' '.join(argv)}" + NL)
        return 2
    path = Path(env["KESTREL2_DATA"]) / VERDICTS
    passed = passed_strategies(path)
    cleared = reviewed(path.with_suffix(".reviewed"))
    sys.stdout.write(_say("new ladder", passed, cleared, passed))
    return 0


if __name__ == "__main__":
    sys.exit(main(os.environ, sys.argv[1:]))
