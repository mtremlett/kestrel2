"""feasibility - BEFORE A-GATE PAPER: the ladder's passed strategies, whether their net pounds
could reach the A-GATE's percent a day (NS-04, AG-01, O233), and its six criteria (G2).

THE COUNT: the new ladder's passed rules, once each; three reviewed ones asked (`.reviewed`).
THE NUMBER (O233): their pounds a day as a percent of `CAPITAL`. THE GATE: six criteria, each
met or not with its reason.
"""

from __future__ import annotations

import json
import math
import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path

from desk import day, rehearse, streak
from desk.command import CAPITAL
from desk.drills import DRILLS, DRILLS_KEPT
from lab import judge_catalogue, judge_trial
from lab.feasibility_fills import fill_cost
from lab.judge_final import VERDICTS, passed_strategies
from lab.judge_pot import FROZEN_LIST, POT_VERDICTS
from lab.ladder_table import NL

NEEDED = 3  #: ladder-passed rules asked before A-GATE paper
POUNDS_A_DAY = Decimal(100)  #: the A-GATE's average net pounds a day (AG-01)
TARGET = POUNDS_A_DAY / CAPITAL * 100  #: the same as a percent a day of the desk's capital
GATE_DRILL_DAYS = 30  #: a drill counts for this long (G2 (5))
#: the lowest and highest gain expected over the sixty, per cent of `CAPITAL`, written once
POT_RANGE = Path("judge", "pot_range.json")
#: the cost of every paper fill but the zoo's beside the model's, as lab.slippage keeps it
POT_COST = Path("desk", "fill_costs_pot.json")
#: his signature of the six, one line of a day and his words, in his hand alone
SIGNATURE = Path("a_gate_signature.txt")
POT_COSTS = 2  #: the pot is judged paying at least this many times the true costs (G2 (3))
#: the drills the A-GATE asks: those the full night rehearses, and the backup's restore
GATE_DRILLS = (*(name for name, _ in DRILLS), "restore a backup")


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


@dataclass(frozen=True)
class PotList:
    """The list of books frozen to be judged as one pot, and the day it was frozen."""

    frozen: date
    books: tuple[str, ...]


@dataclass(frozen=True)
class PotVerdict:
    """One kept judging of a list as one pot: its day, costs paid, three figures and answer."""

    day: date
    books: tuple[str, ...]
    times_true_costs: float
    luck: float
    over_market: float
    inside: float
    passed: bool


def gate(
    first_light: streak.Streak,
    kept: Mapping[str, date],
    lived: int,
    today: date,
    pot: Criterion,
    predicted: Criterion | None = None,
    signed: Criterion | None = None,
) -> Gate:
    """The six criteria (NORTH_STAR G2), each from its own record: the run of counted days, the
    day each drill was last kept and December's faults the rehearsals live. One with no record to
    read is never met."""
    once = first_light.reached or first_light.after > 0  #: ten in a row, now or before
    one = Criterion("FIRST-LIGHT", once, first_light.says())
    sixty = Criterion(
        "sixty more paper sessions",
        first_light.sixty_met,
        f"{first_light.after_counted} counted of {first_light.after} after FIRST-LIGHT, "
        f"{streak.SIXTY_COUNTED} of {streak.SIXTY} asked, the last {streak.SIXTY_LAST} all",
    )
    predicted = predicted or Criterion("paper as predicted", False, "its records were not read")
    signed = signed or Criterion("his signature", False, "its record was not read")
    criteria = (one, sixty, pot, predicted, _drills(kept, lived, today), signed)
    return Gate(criteria, sum(c.met for c in criteria))


def _signature(lines: Sequence[str], today: date) -> tuple[bool, str]:
    """Whether the record's lines are his signature by `today`, and why or why not."""
    if len(lines) != 1:
        return False, f"the record has {len(lines)} lines, one asked"
    told, _, words = lines[0].partition(" ")
    try:
        on = date.fromisoformat(told)
    except ValueError:
        return False, f"not a day and his words: {lines[0]!r}"
    if not words.strip():
        return False, f"a day ({on}) and no words"
    if on > today:
        return False, f"its day ({on}) is still to come"
    return True, f"signed {on}: {words.strip()}"


def _signed(data: Path, today: date) -> Criterion:
    """Criterion six, only ever read: one line, a day not after today and his words."""
    met, path = False, data / SIGNATURE
    try:
        #: a mark some editors put first is not part of the line
        text = path.read_text(encoding="utf-8-sig")  # bounded: one line, by hand
    except FileNotFoundError:
        why = "no record"
    except UnicodeDecodeError:
        why = "the record is not UTF-8 text"
    else:
        met, why = _signature(text.splitlines(), today) if text else (met, "the record is empty")
    return Criterion("his signature", met, f"{why}; only he may write {path.name}")


def _pot(listed: PotList | None, spoken: PotVerdict | None) -> Criterion:
    """Criterion three: the verdict that speaks is of the frozen list, since, dear and passed."""
    met = False
    if listed is None:
        why = "no list is frozen"
    elif spoken is None:
        why = f"no verdict on the list frozen {listed.frozen} is on record"
    elif sorted(spoken.books) != sorted(listed.books):
        why = f"the verdict ({spoken.day}) is of another list than the one frozen"
    elif spoken.day < listed.frozen:
        why = f"the verdict ({spoken.day}) is from before the freeze of {listed.frozen}"
    elif spoken.times_true_costs < POT_COSTS:
        why = f"judged at {spoken.times_true_costs} times the true costs, {POT_COSTS} asked"
    else:
        met = spoken.passed
        figures = f"luck {spoken.luck}, over market {spoken.over_market}, inside {spoken.inside}"
        why = f"the pot {'passed' if met else 'failed'} on {spoken.day}: {figures}"
    return Criterion("whole-pot judgement", met, why)


def _record(text: str, dated: str, where: str) -> tuple[date, tuple[str, ...], dict[str, object]]:
    """One kept pot record: its day, its books and all its parts; a bad one is named."""
    try:
        row = json.loads(text)
        on, books = date.fromisoformat(row[dated]), row["books"]
    except (ValueError, KeyError, TypeError) as bad:
        raise ValueError(f"{where}: not a pot record: {bad!r}") from bad
    if not isinstance(books, list) or not all(isinstance(name, str) for name in books):
        raise ValueError(f"{where}: books is not a list of names: {books!r}")
    return on, tuple(books), row


def _verdict(text: str, where: str) -> PotVerdict:
    """One row of the kept verdicts; a figure or answer of the wrong kind is refused."""
    on, books, row = _record(text, "day", where)
    figures: list[float] = []
    for part in ("times_true_costs", "luck", "over_market", "inside"):
        value = row.get(part)
        if (
            not isinstance(value, int | float)
            or isinstance(value, bool)
            or not math.isfinite(value)
        ):
            raise ValueError(f"{where}: {part} is not a finite number: {value!r}")
        figures.append(value)
    if not isinstance(passed := row.get("passed"), bool):
        raise ValueError(f"{where}: passed is not true or false: {passed!r}")
    costs, luck, over, inside = figures
    return PotVerdict(on, books, costs, luck, over, inside, passed)


def _weight(row: PotVerdict) -> tuple[bool, bool]:
    """Which verdict speaks: one at the costs asked before a cheaper, a failure before a pass."""
    return row.times_true_costs >= POT_COSTS, not row.passed


def _listed(data: Path) -> PotList | None:
    """The frozen list and its day; None when none is frozen, and a bad file is a fault."""
    path = data / FROZEN_LIST
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")  # bounded: one list, frozen once
    frozen, books, _ = _record(text, "frozen", path.name)
    return PotList(frozen, books)


def pot_judged(data: Path) -> Criterion:
    """Criterion three from the kept records; a file that cannot be read is a fault, never met."""
    if (listed := _listed(data)) is None:
        return _pot(None, None)
    spoken: PotVerdict | None = None  #: judged once (G2 (3)): a dear failure stands
    if (kept := data / POT_VERDICTS).exists():
        with kept.open(encoding="utf-8") as record:  #: it only grows: a line at a time
            for number, line in enumerate(record, 1):
                row = _verdict(line, f"{kept.name}:{number}")
                if spoken is None or _weight(row) > _weight(spoken):
                    spoken = row
    return _pot(listed, spoken)


def _range(data: Path) -> tuple[Decimal, Decimal, date, tuple[str, ...]] | None:
    """The written range, its day and its list's names; None when unwritten, a bad file a fault."""
    path = data / POT_RANGE
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")  # bounded: one range, written once
    try:
        written, books, row = _record(text, "written", path.name)
        low, high = Decimal(str(row["low_percent"])), Decimal(str(row["high_percent"]))
        return low, high, written, books
    except (ValueError, KeyError, TypeError, InvalidOperation) as bad:
        raise ValueError(f"{path.name}: not a range: {bad!r}") from bad


def _predicted(data: Path, run: streak.Streak, records: Sequence[day.Record]) -> Criterion:
    """Criterion four: the sixty done, the pot's gain over them inside the range written before
    the first, and the fills' cost, measured by fills that reach into them, within the model's
    limit; all that is wanting is named."""
    wants: list[str] = []
    told = _range(data)
    #: the sessions after FIRST-LIGHT, the latest sixty at most, end the records
    sessions = records[len(records) - run.after :]
    if told is None:
        said = "no range is written"
        wants.append("a written range")
    else:
        low, high, written, books = told
        listed = _listed(data)
        if listed is None or sorted(listed.books) != sorted(books):
            wants.append("a range for the frozen list")
        said = f"range {low} to {high} per cent of the capital, written {written}"
        if sessions and written >= sessions[0].day:
            wants.append(f"a range written before the first session, {sessions[0].day}")
    if not run.sixty_met:
        wants.append("the sixty sessions")
    elif told is not None:
        #: sixty met, each session has its profit
        profits = (r.profit for r in sessions if r.profit is not None)
        gain = sum(profits, Decimal(0)) / CAPITAL * 100
        said += f", gain {gain:.4f}"
        if not told[0] <= gain <= told[1]:
            wants.append("a gain inside the range")
    cost_said, cost_wants = fill_cost(data / POT_COST, sessions[0].day if sessions else None)
    said += cost_said
    wants += cost_wants
    why = said + (f"; wanting {', '.join(wants)}" if wants else "")
    return Criterion("paper as predicted", not wants, why)


def write_range(data: Path, low: str | Decimal, high: str | Decimal, today: date) -> None:
    """Keep the gain expected of the frozen list's pot over the sixty sessions, in per cent of
    `CAPITAL`, with the list's names, once, before any of them has counted."""
    try:
        ends = Decimal(low), Decimal(high)
    except InvalidOperation as bad:
        raise ValueError(f"not per cent: {low} {high}") from bad
    if not all(end.is_finite() for end in ends) or ends[0] > ends[1]:
        raise ValueError(f"the low must not be over the high, got {low} {high}")
    if streak.count(day.records(data / "desk")).after_counted:
        raise ValueError("a session after FIRST-LIGHT has counted: too late to write a range")
    if (listed := _listed(data)) is None:
        raise ValueError("no list is frozen: freeze the pot's list before its range")
    path = data / POT_RANGE
    path.parent.mkdir(parents=True, exist_ok=True)
    row: dict[str, object] = {"low_percent": str(ends[0]), "high_percent": str(ends[1])}
    row |= {"written": f"{today}", "books": list(listed.books)}
    try:
        with path.open("x", encoding="utf-8") as record:
            record.write(json.dumps(row) + NL)
    except FileExistsError as bad:
        raise ValueError(f"{path.name}: a range is already written, never written over") from bad


def _drills(kept: Mapping[str, date], lived: int, today: date) -> Criterion:
    """Criterion five: every drill asked, kept within the last thirty days, and GROUNDHOG."""
    since = today - timedelta(days=GATE_DRILL_DAYS)
    owed = [name for name in GATE_DRILLS if name not in kept or kept[name] < since]
    caught = f"GROUNDHOG {lived} of {len(rehearse.DECEMBER)}, {rehearse.GATE_FAULTS} asked"
    told = (
        f"not passed in {GATE_DRILL_DAYS} days: {', '.join(owed)}" if owed else "all drills fresh"
    )
    met = not owed and lived >= rehearse.GATE_FAULTS
    return Criterion("drills in thirty days", met, f"{told}; {caught}")


def drills_kept(data: Path) -> dict[str, date]:
    """The latest day each drill was kept, from the desk's record, which only grows."""
    path = data / "desk" / DRILLS_KEPT
    latest: dict[str, date] = {}
    if not path.exists():
        return latest
    with path.open(encoding="utf-8") as record:  #: it only grows: a line at a time
        for number, line in enumerate(record, 1):
            day_told, comma, name = line.rstrip("\n").partition(",")
            if not comma or not name:
                raise ValueError(f"{DRILLS_KEPT}:{number}: not a day and a drill: {line!r}")
            try:
                on = date.fromisoformat(day_told)
            except ValueError as bad:
                raise ValueError(f"{DRILLS_KEPT}:{number}: not a day: {day_told!r}") from bad
            latest[name] = max(on, latest.get(name, on))
    return latest


def gate_now(data: Path, today: date) -> Gate:
    """The A-GATE as the records under `data` stand on `today`."""
    lived = sum(bool(fault.scene) for fault in rehearse.DECEMBER)
    records = day.records(data / "desk")
    run = streak.count(records)
    fourth = _predicted(data, run, records)
    kept, sixth = drills_kept(data), _signed(data, today)
    return gate(run, kept, lived, today, pot_judged(data), fourth, sixth)


def _say(head: str, passed: Sequence[str], cleared: frozenset[str], named: Sequence[str]) -> str:
    """The one line: the passed rules `named`, the reviewed ones counted against `NEEDED`."""
    counted = [rule for rule in passed if rule in cleared]
    owed = [rule for rule in passed if rule not in cleared]
    review = f"reviewed: {', '.join(counted) or 'none'}; owed: {', '.join(owed) or 'none'}"
    count = f"{len(counted)} of {NEEDED} asked ({review})"
    return f"{head}: {', '.join(named) or 'none'} passed, {count}, pounds a day not measured{NL}"


def main(env: Mapping[str, str], argv: Sequence[str]) -> int:
    """The count line, then the A-GATE line. `range LOW HIGH` writes the gain expected of the
    frozen list's pot over the sixty sessions, in per cent of the capital; 2 when that is refused,
    or given any other argument."""
    if argv and (argv[0] != "range" or len(argv) != 3):
        sys.stderr.write(f"takes nothing or range LOW HIGH, got: {' '.join(argv)}" + NL)
        return 2
    data = Path(env["KESTREL2_DATA"])
    if argv:
        try:
            write_range(data, argv[1], argv[2], datetime.now(UTC).date())
        except ValueError as refused:
            sys.stderr.write(f"range refused: {refused}" + NL)
            return 2
        return 0
    path = data / VERDICTS
    whole = judge_trial.seen_whole(data, passed_strategies(path))  #: the last year passed too
    passed = tuple(n for n in whole if not judge_catalogue.machinery_test(n))
    cleared = reviewed(path.with_suffix(".reviewed"))
    sys.stdout.write(_say("new ladder", passed, cleared, passed))
    sys.stdout.write(gate_now(data, datetime.now(UTC).date()).says() + NL)
    return 0


if __name__ == "__main__":
    sys.exit(main(os.environ, sys.argv[1:]))
