"""feasibility - BEFORE A-GATE PAPER: how many rules the ladder has passed, and whether what
they made, after every cost, could reach the A-GATE's percent a day (NS-04, AG-01, O233).

THE COUNT. A rule is ladder-passed when any of its cells goes forward by the ladder's own
reading (`verdict.goes`): PASS, every rung run passed, none unrun. A rule is counted once,
however many lines it passed on. Three are asked before paper (`NEEDED`).

THE NUMBER (his ruling O233, 4 Dec: "measure each strategy by its percentage return"). Each
passed rule is given with the pounds it made after every cost over a number of trading days
and the capital it used (measured facts of its tape, never a guess here). Its percent a day is
that as a percent of its capital over those days, so its figure follows the capital. The
set's number is the desk's: each rule's pounds a day, summed once each, as a percent of the
desk's one `CAPITAL` (a percent of a smaller capital is never summed as the desk's). Rules
that earn on the same days are one bet, so the sum is the most the set can say, and the
verdict is read on it: FEASIBLE only with three passed rules and a sum at the A-GATE's percent a day (`TARGET`: its £100 a day over the desk's one
`CAPITAL`, read, never a second number); otherwise it says which is short. It is a ceiling on
what paper can show, never a promise of it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from desk.command import CAPITAL
from lab import verdict

NEEDED = 3  #: ladder-passed rules asked before A-GATE paper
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
    def pounds_a_day(self) -> Decimal:
        """Net pounds a day over its days."""
        return self.pounds / self.days

    @property
    def per_day(self) -> Decimal:
        """Net return a day over its days, as a percent of the capital it used."""
        return self.pounds_a_day / self.capital * 100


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


def passed_rules(rows: Sequence[verdict.Row]) -> tuple[str, ...]:
    """The rules with a cell that goes forward, each once, in the order first met."""
    return tuple(dict.fromkeys(row["cell"][0] for row in rows if verdict.goes(row)))


def measure(rows: Sequence[verdict.Row], earned: Sequence[Earned]) -> Feasibility:
    """The count from the ladder's rows and the number from the passed rules' records.

    A record for a rule the ladder has not passed, or two for one rule, is refused: the sum
    would count what the ladder never cleared, or count a rule twice."""
    passed = passed_rules(rows)
    names = [one.rule for one in earned]
    if stray := sorted(set(names) - set(passed)):
        raise ValueError(f"records for rules the ladder has not passed: {', '.join(stray)}")
    if len(set(names)) != len(names):
        raise ValueError(f"two records for one rule among: {', '.join(names)}")
    per_day = sum((one.pounds_a_day for one in earned), Decimal(0)) / CAPITAL * 100
    short: list[str] = []
    if len(passed) < NEEDED:
        short.append(f"{len(passed)} rules passed, {NEEDED} asked")
    if per_day < TARGET:
        short.append(f"{per_day:.4f}% a day, {TARGET:.4f}% asked")
    return Feasibility(passed, per_day, tuple(short))
