"""feasibility - BEFORE A-GATE PAPER: the ladder's passed strategies, whether their net pounds
could reach the A-GATE's percent a day (NS-04, AG-01, O233), and its six criteria (G2).

THE COUNT: the new ladder's passed rules, once each; three reviewed ones asked (`.reviewed`).
THE NUMBER (O233): their pounds a day as a percent of `CAPITAL`. THE GATE: six criteria, each
met or not with its reason.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from desk import day, streak
from desk.command import CAPITAL
from lab import judge_catalogue, judge_trial
from lab.judge_final import VERDICTS, passed_strategies
from lab.ladder_table import NL

NEEDED = 3  #: ladder-passed rules asked before A-GATE paper
POUNDS_A_DAY = Decimal(100)  #: the A-GATE's average net pounds a day (AG-01)
TARGET = POUNDS_A_DAY / CAPITAL * 100  #: the same as a percent a day of the desk's capital


@dataclass(frozen=True)
class Earned:
    """One passed rule's net pounds after every cost over `days` days, on its `capital`."""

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
    """The count and the number from the records; one for an unpassed rule, or two, is refused."""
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
    """Rules a blind review cleared, from a `.reviewed` file; a line with no review id is refused"""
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


@dataclass(frozen=True)
class Criterion:
    """One A-GATE criterion: met or not, and the plain reason."""

    name: str
    met: bool
    why: str


@dataclass(frozen=True)
class Gate:
    """The A-GATE's six criteria, in the north star's order, and how many are met."""

    criteria: tuple[Criterion, ...]
    met: int

    def says(self) -> str:
        """One line, opening with the count of six."""
        told = "; ".join(
            f"{c.name} {'met' if c.met else 'not met'}: {c.why}" for c in self.criteria
        )
        return f"A-GATE: {self.met} of {len(self.criteria)}: {told}"


def gate(first_light: streak.Streak) -> Gate:
    """The six criteria (NORTH_STAR G2). Only FIRST-LIGHT is measured; his signature never is."""
    rest = "sixty more paper sessions;whole-pot judgement;paper as predicted;drills in thirty days"
    one = Criterion("FIRST-LIGHT", first_light.reached, first_light.says())
    open_ = [Criterion(n, False, "not yet measured") for n in rest.split(";")]
    sign = Criterion("his signature", False, "his alone, no input meets it")
    return Gate((one, *open_, sign), int(one.met))


def _say(head: str, passed: Sequence[str], cleared: frozenset[str], named: Sequence[str]) -> str:
    """The one line: the passed rules `named`, the reviewed ones counted against `NEEDED`."""
    counted = [rule for rule in passed if rule in cleared]
    owed = [rule for rule in passed if rule not in cleared]
    review = f"reviewed: {', '.join(counted) or 'none'}; owed: {', '.join(owed) or 'none'}"
    count = f"{len(counted)} of {NEEDED} asked ({review})"
    return f"{head}: {', '.join(named) or 'none'} passed, {count}, pounds a day not measured{NL}"


def main(env: Mapping[str, str], argv: Sequence[str]) -> int:
    """The count line, then the A-GATE line; 2 when given an argument, as it takes none."""
    if argv:
        sys.stderr.write(f"takes no argument, got: {' '.join(argv)}" + NL)
        return 2
    data = Path(env["KESTREL2_DATA"])
    path = data / VERDICTS
    whole = judge_trial.seen_whole(data, passed_strategies(path))  #: the last year passed too
    passed = tuple(n for n in whole if not judge_catalogue.machinery_test(n))
    cleared = reviewed(path.with_suffix(".reviewed"))
    sys.stdout.write(_say("new ladder", passed, cleared, passed))
    sys.stdout.write(gate(streak.count(day.records(data))).says() + NL)
    return 0


if __name__ == "__main__":
    sys.exit(main(os.environ, sys.argv[1:]))
