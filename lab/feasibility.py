"""feasibility - BEFORE A-GATE PAPER: how many rules the ladder has passed, and whether what
they made, after every cost, could reach the A-GATE's percent a day (NS-04, AG-01, O233).

THE COUNT. A rule is ladder-passed when any of its cells goes forward by the ladder's own
reading (`verdict.goes`): PASS, every rung run passed, none unrun. A rule is counted once,
however many lines it passed on. Three reviewed ones are asked before paper (`NEEDED`).

THE NUMBER (his ruling O233, 4 Dec: "measure each strategy by its percentage return"). Each
passed rule is given with the pounds it made after every cost over a number of trading days
and the capital it used (measured facts of its tape, never a guess here). Its percent a day is
that as a percent of its capital over those days, so its figure follows the capital. The
set's number is the desk's: each rule's pounds a day, summed once each, as a percent of the
desk's one `CAPITAL` (a percent of a smaller capital is never summed as the desk's). Rules
that earn on the same days are one bet, so the sum is the most the set can say. FEASIBLE only
with three passed rules and the summed pounds a day, exact, at `POUNDS_A_DAY` (pounds with pounds,
no last digit lost; `TARGET` is its percent, for the figure shown); else it says which is short.

THE COMMAND. With no tag, `python -m lab.feasibility` counts every set of `ladder_sets.SETS` once.
`python -m lab.feasibility <TAG>` reads the judged set's results file once and
prints the count on one line; its pounds a day are not measured until records are given.
A passed rule counts toward the three only once its blind review is recorded (R-RUNNER-40): the
set's `<TAG>.reviewed` beside it, one line a cleared rule, then the review's PR or record id. No
file, nothing counted; a rule a later run no longer passes drops out by itself.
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
from lab import ladder, ladder_sets, verdict
from lab.ladder_kept import Kept
from lab.ladder_table import NL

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
    pounds = sum((Fraction(one.pounds) / one.days for one in earned), Fraction(0))
    per_day = Decimal(pounds.numerator) / pounds.denominator / CAPITAL * 100
    short: list[str] = []
    if len(passed) < NEEDED:
        short.append(f"{len(passed)} rules passed, {NEEDED} asked")
    if pounds < POUNDS_A_DAY:
        short.append(f"{per_day:.4f}% a day, {TARGET:.4f}% asked")
    return Feasibility(passed, per_day, tuple(short))


def pooled_rows(table: Path) -> list[verdict.Row]:
    """The cells of a set's table for each rule whose lines are pooled, where its basket answers
    (a pooled line has no answer of its own; a rule judged line by line has no basket counted,
    and the basket is never kept in the results file); none without a table."""
    if not table.exists():
        return []
    tabled = json.loads(table.read_text("utf-8"))  # bounded: one table a set, written whole
    return [
        cell
        for rule in tabled["rules"]
        if any(c.get("unrun", {}).get("folds") == verdict.POOLED for c in rule["cells"])
        for cell in rule["cells"]
    ]


def reviewed(path: Path) -> frozenset[str]:
    """The rules a blind review cleared, from the set's `.reviewed` file; none without one.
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


def _set_answer(data: Path, stem: str, table: str) -> tuple[tuple[str, ...], frozenset[str]] | None:
    """A set's passed rules and its reviewed ones, or None when it has no results file; its
    table is named by its plan's tag (`table`), its results by its stem."""
    path = data / ladder.FOLDER / f"{stem}.jsonl"
    if not path.exists():
        return None
    passed = passed_rules(
        [*Kept(path).rows(), *pooled_rows(path.parent / "sets" / f"{table}.json")]
    )
    return passed, reviewed(path.with_suffix(".reviewed"))


def _say(head: str, passed: Sequence[str], cleared: frozenset[str], named: Sequence[str]) -> str:
    """The one line: the passed rules `named`, the reviewed ones counted against `NEEDED`."""
    counted = [rule for rule in passed if rule in cleared]
    owed = [rule for rule in passed if rule not in cleared]
    review = f"reviewed: {', '.join(counted) or 'none'}; owed: {', '.join(owed) or 'none'}"
    count = f"{len(counted)} of {NEEDED} asked ({review})"
    return f"{head}: {', '.join(named) or 'none'} passed, {count}, pounds a day not measured{NL}"


def every_set(data: Path) -> str:
    """The line over every set of `ladder_sets.SETS` with a plan and a results file: each passed
    rule once, named with the sets it passed in, reviewed when any of them reviewed it; a set with
    no results file is left out and named."""
    where: dict[str, list[str]] = {}
    cleared: set[str] = set()
    left: list[str] = []
    for one in ladder_sets.SETS.values():
        if one.plan is None:
            continue
        answer = _set_answer(data, one.plan.stem, str(one.plan.tag))
        if answer is None:
            left.append(one.plan.stem)
            continue
        for rule in answer[0]:
            where.setdefault(rule, []).append(one.plan.stem)
        cleared |= answer[1]
    named = [f"{rule} ({', '.join(sets)})" for rule, sets in where.items()]
    line = _say("all sets", list(where), frozenset(cleared), named)
    return line + (f"left out, no results file: {', '.join(left)}" + NL if left else "")


def main(env: Mapping[str, str], argv: Sequence[str]) -> int:
    """The command: the set's passed rules and the reviewed ones' count against `NEEDED`, on
    one line, the reviewed named; 1, naming the path, when the set has no results file. With no
    tag, every set's, each rule once (`every_set`)."""
    data = Path(env["KESTREL2_DATA"])
    if not argv:
        sys.stdout.write(every_set(data))
        return 0
    answer = _set_answer(data, argv[0], argv[0])
    if answer is None:
        path = data / ladder.FOLDER / f"{argv[0]}.jsonl"
        sys.stderr.write(f"no results file for set {argv[0]}: {path}" + NL)
        return 1
    sys.stdout.write(_say(argv[0], answer[0], answer[1], answer[0]))
    return 0


if __name__ == "__main__":
    sys.exit(main(os.environ, sys.argv[1:]))
