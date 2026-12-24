"""promotion - BEFORE PAPER, AND AFTER IT: a strategy goes onto paper only with the ladder's
pass and a kill condition written first, and comes off it promoted only on thirty effective
paper trades, net positive (STR-17, LAD-11).

BEFORE PAPER. A candidate is a strategy of the desk's with the ladder's own row for its BASKET
(`lab/basket.py`: its lines pooled, set beside their market; easing 2, R-RUNNER-225, O193), never
a bare word and never a line's row: a line alone promotes nothing. The five checks
(`basket.asked`: costs, luck, years, market, survival) said on it, read again by the one rule
(`verdict.five_checks`) a PASS, and the row saying the same; no rung is listed unrun on it,
reproduction among them: a rule no author's test binds is judged on determinism, a rule one
binds is reproduced first (rungs-eponymous), and a row written before either (`verdict.NO_FIGURE`)
is held back as unrun (O95 I9). It is one of the desk's five or an eponymous
rule (`lab/rulebook.py`), each graduating by the same gate; and with its kill condition: the
numbers, written down before its first paper trade, at which it is stopped. Its line was judged for
luck at its set's full count of trials, every one its register holds: a line judged when the
register held fewer is luck corrected for less than was tried (rungs-eponymous). Written first,
because a limit chosen while the losses are being watched is always a little further off. A
candidate without the pass or without the condition cannot be made at all. It carries the places it
may trade at, no more than its Monte Carlo drew the book at (`passed_size`, from its survival
rung); the sizing path that reads it is not built here. The
condition is two measured things, either one enough: its paper profit after every cost fallen
so many pounds beneath its highest point (nothing made, until it has been ahead), or so many
trades lost in a row. A fall deeper than the desk-wide stop's (AG-05) is no condition, and is
refused.

ON PAPER. The facts are the desk's own ledger's: its fills (`book.fills`) and the round
trips made of them (`book.round_trips`), in pounds after every cost of both legs; nothing is
priced here. An order filled in parts is one trade, its round trips put together, and it is
a trade only once every share it bought is sold: until then the money its sales made is
counted, and it is no trade. Another strategy's fills are not read. A buy on or before the
day the condition was written is refused loudly, held or sold: the condition would be
judging what it was written after. Refused too: round trips the fills do not hold, and an
order that bought again after a day it sold on, which is two trades under one name. The
standing is read at a day's end, after the day's record, never part-way through its sales.

EFFECTIVE TRADES. Trades held together are one bet made several times: five lines bought
on one morning rise and fall with the one market. So the trades counted are the most that
can be chosen with no two held on the same day, a day one is sold and another bought
counted as shared. It errs low, on purpose: thirty bets that looked like more is the old
desk's mistake.

THE STANDING, in the ladder's own words (`rung.Answer`). FAIL: killed by its own condition, and
nothing after revives it. THIN: not killed, and under thirty effective trades, whatever they
made: not enough evidence, never a fail, and none yet is not a fault. DOUBT: thirty or more and
not a penny ahead after costs, by the one rounding policy: kept on paper, not promoted. PASS:
thirty or more, net positive, never killed. The fall is read on the money, at the end of each
day a sale was made on, the day's sales together, a part sale's with the rest. The row of losers
is read on whole trades in the order the ledger sold their last shares, a trade that made
nothing ending the row. Both read only what cannot change afterwards, so a later sale never
unmakes a kill. Only sales are read: a held share's loss is the stop's to bound.

NAMED IN THE PLAN. A graduate goes onto paper only as `docs/PLAN.md` names it, once, with the day
its condition was written and the condition itself (`{graduate: <rule>; declared: <YYYY-MM-DD>;
fall: <pounds>; losers: <n>}`): the plan is the condition's one home, read whole or refused.

INCUBATION (easing 3, R-RUNNER-225). A rule whose pooled basket the ladder calls INCUBATE is no
candidate and no pass. It trades small on its own line of the book (`desk/incubation.py`), and is
promoted only on that line's paper record, read as any standing is, and his yes: his own words,
for that rule, given once the record he said them to stood at PASS; and never once killed.
"""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from desk import book
from desk.book import RoundTrip
from desk.broker import Fill
from desk.command import CAPITAL
from desk.incubation import INC
from desk.lines import TRADED
from desk.orders import Settings, pennies, strategy_of
from desk.rounds import KILLED_ON
from desk.strategy import STRATEGIES
from lab import basket, judge_catalogue, judge_trial, ladder_sets, search_door, trials
from lab.judge_final import VERDICTS, passed_strategies, trial_sizes
from lab.judge_holdings import AT_MONTH_ENDS_TAIL
from lab.judge_strategies import EIGHT
from lab.ladder import FOLDER
from lab.ladder_kept import Kept
from lab.plan_cards import rendered
from lab.rulebook import eponymous
from lab.rung import MIN_TRADES, Answer
from lab.verdict import INCUBATE, five_checks
from lab.verdict_parts import _keep

#: The rules that may graduate to paper: the desk's five, every eponymous rule and the board's.
RULES = frozenset(STRATEGIES) | frozenset(eponymous()) | frozenset(EIGHT)
#: and those the plan may name on the board's own pass alone (`Judged`): the catalogue's it judges
#: and the frozen strategy list's (`search_door`), save a machinery test, never promoted by his
#: ruling whatever the board says of it
_FED = (*judge_catalogue.fed(), *search_door.names())
JUDGEABLE = RULES | {n for n in _FED if not judge_catalogue.machinery_test(n)}

#: The desk-wide stop's fall (AG-05, pounds): its share of the capital, both the desk's own, read
#: here; no candidate's kill condition may sit beneath it.
DEEPEST = Settings(CAPITAL).peak_fall * CAPITAL
#: How its survival rung says the places its Monte Carlo drew the book at (`book_fall.judge_book`).
PLACES = re.compile(r"books of (\d+) places")


@dataclass(frozen=True)
class Kill:
    """A kill condition: either part met, and the strategy is stopped."""

    fall: Decimal  #: pounds beneath its highest paper profit, after every cost
    losers: int  #: trades lost, one after another

    def __post_init__(self) -> None:
        if not (self.fall.is_finite() and 0 < self.fall <= DEEPEST):
            raise ValueError(
                f"a fall of {self.fall} pounds: one above nothing, to {DEEPEST}, the desk's AG-05"
            )
        if self.losers < 1:
            raise ValueError(f"{self.losers} losing trades in a row is no condition")


@dataclass(frozen=True)
class _OnPaper:
    """A rule put on paper: the ladder's row for its pooled basket, and its kill condition."""

    ladder: Mapping[str, Any]  #: the ladder's row for the rule's basket, its lines pooled
    declared: date  #: the day its kill condition was written; its paper trades come after
    kill: Kill
    register: int  #: the set's full trial count (`trials.count`); its line judged at no fewer

    @property
    def rule(self) -> str:
        """The rule the ladder judged, as its own line names it."""
        return str((self.ladder.get("cell") or [""])[0])

    def __post_init__(self) -> None:
        """Refused unless the ladder ran every rung it asks and judged at the register's count."""
        unrun = self.ladder.get("unrun")
        if not isinstance(unrun, Mapping):
            raise ValueError(f"{self.rule} has not passed the ladder: no rungs unrun said")
        if unrun:
            raise ValueError(f"{self.rule} has not passed the ladder: unrun {unrun}")
        judged = self.ladder.get("trials")
        if not isinstance(judged, int) or self.register < 1 or judged < self.register:
            raise ValueError(
                f"{self.rule} was judged against {judged} trials, its set's register "
                f"{self.register}: its luck test is owed at the full count"
            )


@dataclass(frozen=True)
class Candidate(_OnPaper):
    """A strategy allowed onto paper: the ladder's line passing it, and its kill condition first."""

    @property
    def strategy(self) -> str:
        """Its name on the book: the desk's rule itself."""
        return self.rule

    size: int  #: the places it trades at, at most the Monte Carlo's own (`passed_size`)

    def __post_init__(self) -> None:
        if self.strategy not in RULES:
            raise ValueError(f"{self.strategy}: no strategy of the desk's to put on paper")
        _basket(self.strategy, self.ladder)
        super().__post_init__()
        rungs, said = self.ladder.get("rungs") or {}, self.ladder.get("answer")
        graded = {name: _graded((rungs.get(name) or [""])[0]) for name in basket.asked()}
        answers = {name: said for name, said in graded.items() if said is not None}
        if len(answers) != len(graded):
            raise ValueError(f"{self.strategy} has not passed the ladder: no answer in {rungs}")
        verdict = five_checks(answers, NO_YEARLY_SHARPE)
        if verdict != Answer.PASS.name or said != verdict or self.ladder.get("every") is not True:
            raise ValueError(
                f"{self.strategy} has not passed the ladder: its five checks give {verdict}, "
                f"its line says {said}, every rung {self.ladder.get('every')}"
            )
        passed = passed_size(self.ladder)
        if not 1 <= self.size <= passed:
            raise ValueError(
                f"{self.strategy}: {self.size} places, its Monte Carlo passed at {passed}"
            )


def passed_size(row: Mapping[str, Any]) -> int:
    """The places the row's survival rung drew its book at: the most a candidate may trade at."""
    reason = str((row.get("rungs", {}).get("survival") or ["", ""])[1])
    if (found := PLACES.search(reason)) is None:
        raise ValueError(f"{reason!r}: its survival rung names no places its Monte Carlo passed at")
    return int(found.group(1))


#: The years rung is a graded check of its own here, so no separate yearly Sharpe is stopped on.
NO_YEARLY_SHARPE = 0.0

#: A graduate as the plan names it, its kill condition beside it; and any line meaning to.
GRADUATE, MEANT = (
    re.compile(
        r"\{graduate: (\w+(?:[ -]\w+)*(?:\[\w+=[\w.]+\])?); "
        r"declared: (\d{4}-\d\d-\d\d); fall: ([\d.]+); losers: (\d+)\}"
    ),
    re.compile(r"\{graduate:[^}]*\}"),
)


def _no_test(rule: str) -> None:
    """Refuse a machinery test, or a month-end form of the four, by name."""
    if judge_catalogue.machinery_test(rule):
        raise ValueError(f"{rule}: never promoted, {judge_catalogue.NOT_EVIDENCE}")
    if rule.endswith(AT_MONTH_ENDS_TAIL):
        raise ValueError(f"{rule}: never promoted, only its daily strategy may be")


def named(plan: str) -> dict[str, tuple[date, Kill]]:
    """The graduates the plan names, each once, with the day and kill condition written there."""
    found: dict[str, tuple[date, Kill]] = {}
    for meant in MEANT.findall(plan):
        if not (said := GRADUATE.fullmatch(meant)):
            raise ValueError(f"{meant}: a graduate is named as {GRADUATE.pattern}")
        rule, day, fall, losers = said.groups()
        _no_test(rule)
        if rule in found or rule not in JUDGEABLE:
            raise ValueError(f"{rule}: named twice in the plan, or no strategy of the desk's")
        found[rule] = date.fromisoformat(day), Kill(Decimal(fall), int(losers))
    return found


@dataclass(frozen=True)
class Trial:
    """A strategy the new ladder put on paper trial: its own small line, apart from the desk's
    rules, at the size its survival rung named. Never a graduate, never counted as passed."""

    rule: str
    size: float
    declared: date
    kill: Kill

    @property
    def strategy(self) -> str:
        """Its name on the book: its own line."""
        return INC + self.rule


TRIAL = re.compile(
    r"\{incubate: (\w+(?:[ -]\w+)*(?:\[\w+=[\w.]+\])?); "
    r"declared: (\d{4}-\d\d-\d\d); fall: ([\d.]+); losers: (\d+)\}"
)


def on_trial(plan: str, home: Path) -> tuple[Trial, ...]:
    """The strategies the plan names for trial (`{incubate: ...}`, kill condition written first),
    each on its newest kept PAPER TRIAL answer: one without it is refused by name."""
    sizes, trials_, seen = trial_sizes(home / VERDICTS), [], set[str]()
    for meant in re.findall(r"\{incubate:[^}]*\}", plan):
        if not (said := TRIAL.fullmatch(meant)):
            raise ValueError(f"{meant}: a trial is named as {TRIAL.pattern}")
        rule, day, fall, losers = said.groups()
        _no_test(rule)
        if rule in seen or rule not in sizes:
            raise ValueError(f"{rule}: named twice, or its newest answer is no paper trial")
        seen.add(rule)
        trials_.append(
            Trial(rule, sizes[rule], date.fromisoformat(day), Kill(Decimal(fall), int(losers)))
        )
    return tuple(trials_)


def graduate(plan: str, row: Mapping[str, Any], register: int) -> Candidate:
    """The candidate for the ladder's row on the day and kill condition the plan names it with:
    a rule the plan does not name has no paper day."""
    rule = str((row.get("cell") or [""])[0])
    if rule not in (graduates := named(plan)):
        raise ValueError(f"{rule} is not named in the plan with its kill condition: no paper day")
    return Candidate(row, *graduates[rule], register, passed_size(row))


def _basket(strategy: str, ladder: Mapping[str, Any]) -> None:
    """Refused unless the row is a basket's (a line alone promotes nothing) saying every rung
    asked of it (`basket.asked`)."""
    if tuple((ladder.get("cell") or [""])[1:3]) != basket.NAME:
        raise ValueError(
            f"{strategy} has not passed the ladder: {ladder.get('cell')} is no basket's row, "
            f"and a line alone promotes nothing"
        )
    if missing := [name for name in basket.asked() if name not in ladder.get("rungs", {})]:
        raise ValueError(f"{strategy} has not passed the ladder: {missing} not said")


def _graded(name: object) -> Answer | None:
    """A rung's answer as the ladder's line writes it: its grade WEAK (`verdict.reported`) is a
    DOUBT, weak to the scorecard alike; a name that is no answer is None."""
    return Answer.DOUBT if name == "WEAK" else Answer.__members__.get(str(name))


@dataclass(frozen=True)
class Incubating(_OnPaper):
    """A rule on paper at incubation's small size: its pooled basket's line of the ladder saying
    INCUBATE, every rung run, and its kill condition first. Never a candidate: it did not pass."""

    @property
    def strategy(self) -> str:
        """Its name on the book: its own line, apart from the desk's rules."""
        return INC + self.rule

    def __post_init__(self) -> None:
        if self.rule not in RULES:
            raise ValueError(f"{self.rule}: no strategy of the desk's to incubate")
        cell, said = list(self.ladder.get("cell") or []), self.ladder.get("answer")
        if said != INCUBATE or cell[1:3] != list(basket.NAME):
            raise ValueError(
                f"{self.rule}: {said} on {cell[1:3]} is not the ladder's {INCUBATE} on its "
                "pooled basket"
            )
        super().__post_init__()


@dataclass(frozen=True)
class Judged:
    """A plan graduate the new ladder passed (`judge_final.passed_strategies`: its newest answer
    PASSED, its last year opened and passed too; a PAPER TRIAL is easing 3's small line, never a
    candidate), with its kill condition."""

    strategy: str
    declared: date
    kill: Kill

    def __post_init__(self) -> None:
        _no_test(self.strategy)
        if self.strategy not in JUDGEABLE:
            raise ValueError(f"{self.strategy}: no strategy of the desk's to put on paper")


@dataclass(frozen=True)
class Yes:
    """His yes to promote one incubating rule: his own words, and the day he gave them."""

    rule: str
    said: date
    words: str

    def __post_init__(self) -> None:
        if not self.words.strip():
            raise ValueError(
                f"a yes for {self.rule} on {self.said} quotes his own words, or is none"
            )


@dataclass(frozen=True)
class Trade:
    order: str  #: the id of the order that bought it
    bought: date
    sold: date  #: the day its last share was sold
    profit: Decimal  #: pounds, after every cost


@dataclass(frozen=True)
class Standing:
    candidate: Candidate | Incubating | Judged
    trades: int  #: its paper trades wholly sold, an order filled in parts once
    effective: int  #: the most of them no two of which were held on one day
    profit: Decimal  #: pounds, after every cost, of every sale so far
    killed: str | None  #: the day its kill condition was met, and which part; None if never
    answer: Answer


def standing(
    candidate: Candidate | Incubating | Judged, fills: Iterable[Fill], trips: Iterable[RoundTrip]
) -> Standing:
    """Where a candidate stands on its paper trades so far, from the desk's own ledger: its
    fills, and the round trips made of them."""
    bought = _bought(candidate, fills)
    mine = [t for t in trips if strategy_of(t.buy.order_id) == candidate.strategy]
    trades = _trades(bought, mine)
    profit, killed = (
        sum((t.profit for t in mine), Decimal(0)),
        _killed(candidate.kill, mine, trades),
    )
    bets = effective(trades)
    if killed is not None:
        answer = Answer.FAIL
    elif bets < MIN_TRADES:
        answer = Answer.THIN
    else:
        answer = Answer.PASS if pennies(profit) > 0 else Answer.DOUBT
    return Standing(candidate, len(trades), bets, profit, killed, answer)


def promoted(
    rule: Incubating, fills: Sequence[Fill], trips: Sequence[RoundTrip], yes: Yes | None
) -> bool:
    """Whether an incubating rule is promoted: its own book line's paper record at PASS when he
    said yes, his yes for this rule, and the record at PASS still (a kill since is final)."""
    if yes is None or yes.rule != rule.rule:
        return False
    then = [trip for trip in trips if trip.sell.day <= yes.said]
    return all(standing(rule, fills, record).answer is Answer.PASS for record in (then, trips))


def killed(
    candidates: Iterable[Candidate | Judged], fills: Sequence[Fill], trips: Sequence[RoundTrip]
) -> frozenset[str]:
    """The strategies whose own kill condition is met on the desk's ledger: the set the day's
    run is given (`day.trade`'s `killed`), so none of them buys again (R-RUNGS-7)."""
    standings = (standing(candidate, fills, trips) for candidate in candidates)
    return frozenset(s.candidate.strategy for s in standings if s.answer is Answer.FAIL)


def graduates(plan: str, home: Path) -> tuple[Candidate | Judged, ...]:
    """THE PLAN'S GRADUATES, each on a basket line of the ladder's results that passes it (a
    set of `ladder_sets.SETS`, at its register's count), else on the new ladder's PASSED answer
    (`Judged`, G2-G3): one neither passes is refused by name."""
    rules, passed, refused = named(plan), dict[str, Candidate | Judged](), dict[str, str]()
    for one in (each.plan for each in ladder_sets.SETS.values() if each.plan is not None):
        results = home / FOLDER / f"{one.stem}.jsonl"
        for row in Kept(results).rows():
            rule = str(row["cell"][0])
            if rule not in rules or tuple(row["cell"][1:3]) != basket.NAME:
                continue
            register = trials.count(results.with_suffix(".trials.jsonl"), one.question)
            try:
                passed[rule] = graduate(plan, row, register)
            except ValueError as no:  #: this line does not pass it; another set's may, else told
                refused[rule] = str(no)
    for rule in judge_trial.seen_whole(home, passed_strategies(home / VERDICTS)):
        if rule in rules and rule not in passed:
            passed[rule] = Judged(rule, *rules[rule])
    if missing := sorted(rules.keys() - passed.keys()):
        said = [refused.get(rule, "no basket line") for rule in missing]
        raise ValueError(f"{missing}: named in the plan, passed by no basket line: {said}")
    return tuple(passed.values())


def keep(root: Path, names: Iterable[str]) -> None:
    """THE KILL VERDICTS KEPT FOR THE DESK (R-RUNGS-7): its `KILLED_ON` file beside INCUBATE in
    its root, one strategy's name a line, written whole or not at all (`verdict_parts._keep`)."""
    _keep(root / KILLED_ON, "".join(f"{name}\n" for name in sorted(names)))


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.promotion killed <root>`: the plan's graduates judged on the desk's ledger
    in root (`book.fills`, `book.round_trips`), the ones killed kept in its file; run each round."""
    if len(argv) != 2 or argv[0] != "killed":
        raise SystemExit("usage: python -m lab.promotion killed <the desk's root>")
    root = Path(argv[1])
    text = rendered(Path(__file__).parents[1])
    on_paper = graduates(text, Path(env["KESTREL2_DATA"]))
    keep(root, killed(on_paper, book.fills(root), book.round_trips(root, TRADED)))
    return 0


def promised_floor(weekly: Sequence[Decimal]) -> Decimal:
    """The backtest's weekly range at the promotion, its lower end: two spreads beneath its mean.
    Written then, with the kill condition, and kept; paper never moves it."""
    mean = sum(weekly, Decimal(0)) / len(weekly)
    spread = (sum(((w - mean) * (w - mean) for w in weekly), Decimal(0)) / len(weekly)).sqrt()
    return mean - 2 * spread


def fading(
    strategy: str, floor: Decimal, trips: Iterable[RoundTrip], since: date, through: date
) -> str | None:
    """The pause for an edge that has faded: the strategy's own paper sales, week by week (Monday
    to Sunday, whole weeks ending on or before `through`, a week of no sale made nothing), beneath
    the promised floor two weeks running, counted from the first whole week after `since` (the
    promotion), so a strategy that stops trading is paused too.
    It names the strategy, the weeks and the figures."""
    weeks: dict[date, Decimal] = {}
    for trip in trips:
        if strategy_of(trip.buy.order_id) == strategy:
            monday = trip.sell.day - timedelta(days=trip.sell.day.weekday())
            weeks[monday] = weeks.get(monday, Decimal(0)) + trip.profit
    week, under = since + timedelta(days=7 - since.weekday()), 0
    last: list[tuple[date, Decimal]] = []
    while week + timedelta(days=6) <= through:
        made = weeks.get(week, Decimal(0))
        under = under + 1 if made < floor else 0
        last = [*last, (week, made)][-2:]
        if under >= 2:
            (first, one), (second, two) = last
            return (
                f"{strategy} paused: the weeks of {first} and {second} made {pennies(one)} and "
                f"{pennies(two)}, beneath its promised weekly floor of {pennies(floor)}"
            )
        week += timedelta(days=7)
    return None


def effective(trades: Sequence[Trade]) -> int:
    """The most trades that can be chosen with no two held on the same day."""
    count, last = 0, date.min
    for trade in sorted(trades, key=lambda t: t.sold):
        if trade.bought > last:
            count, last = count + 1, trade.sold
    return count


def _bought(
    candidate: Candidate | Incubating | Judged, fills: Iterable[Fill]
) -> dict[str, tuple[int, date]]:
    """The shares each of the candidate's orders bought and the last day it bought on, every
    one after the declaration."""
    bought: dict[str, tuple[int, date]] = {}
    for fill in fills:
        if fill.quantity < 0 or strategy_of(fill.order_id) != candidate.strategy:
            continue
        if fill.day <= candidate.declared:
            raise ValueError(
                f"{fill.order_id}: bought on {fill.day}, not after its kill condition was "
                f"written ({candidate.declared}): a condition judges only what follows it"
            )
        shares, last = bought.get(fill.order_id, (0, fill.day))
        bought[fill.order_id] = shares + fill.quantity, max(last, fill.day)
    return bought


def _trades(
    bought: Mapping[str, tuple[int, date]], trips: Sequence[RoundTrip]
) -> tuple[Trade, ...]:
    """The orders wholly sold, each one's round trips put together, in the order the ledger
    sold their last shares."""
    sold: dict[str, int] = {}
    whole: dict[str, Trade] = {}
    for trip in trips:
        order = trip.buy.order_id
        sold[order] = sold.get(order, 0) + trip.buy.quantity
        shares, last = bought.get(order, (0, date.min))
        if sold[order] > shares:
            raise ValueError(f"{order}: more shares sold than the fills given bought")
        if trip.sell.day < last:
            raise ValueError(f"{order}: bought again on {last}, after a sale on {trip.sell.day}")
        part = whole.pop(order, Trade(order, trip.buy.day, trip.sell.day, Decimal(0)))
        whole[order] = Trade(
            order,
            min(part.bought, trip.buy.day),
            max(part.sold, trip.sell.day),
            part.profit + trip.profit,
        )
    done = (trade for order, trade in whole.items() if sold[order] == bought[order][0])
    return tuple(sorted(done, key=lambda t: t.sold))


def _killed(kill: Kill, trips: Sequence[RoundTrip], trades: Sequence[Trade]) -> str | None:
    """The first day the condition was met, and which part of it; None if it never was."""
    met: list[tuple[date, str]] = []
    days: dict[date, Decimal] = {}
    for trip in trips:
        days[trip.sell.day] = days.get(trip.sell.day, Decimal(0)) + trip.profit
    made = highest = Decimal(0)
    for day in sorted(days):
        made += days[day]
        if highest - made >= kill.fall:
            met.append(
                (day, f"by {day} it had fallen {pennies(highest - made)} from its highest point")
            )
            break
        highest = max(highest, made)
    row = 0
    for trade in trades:
        row = row + 1 if trade.profit < 0 else 0
        if row >= kill.losers:
            met.append((trade.sold, f"by {trade.sold} it had lost {row} trades in a row"))
            break
    return min(met)[1] if met else None


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
