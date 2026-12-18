"""verdict - THE LADDER'S VERDICT ON ONE CELL: every rung's answer with its reason, the rungs
not run with theirs, and the one rule over them (`lab/ladder.py` holds the spec this builds)."""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from statistics import NormalDist, mean, stdev
from typing import Any

from desk.command import CAPITAL
from desk.lines import Line
from desk.orders import Settings
from desk.store import Bar
from lab import (
    cell,
    deflated,
    folds,
    holding,
    luck,
    market,
    plateau,
    reproduce,
    rulebook,
    rung,
    rung_regimes,
    shuffle,
    stress,
    tape,
    trials,
    weather,
)
from lab.cell import Cell
from lab.deflated import Deflated
from lab.folds import Pooled
from lab.published_epon import TESTED
from lab.reproduce import Reproduction
from lab.rung import Answer, Rates, Verdict
from lab.stress import Stressed
from lab.verdict_parts import (
    COLUMNS as COLUMNS,
)
from lab.verdict_parts import (
    INCUBATE as INCUBATE,
)
from lab.verdict_parts import (
    POOLED as POOLED,
)
from lab.verdict_parts import (
    STATUS as STATUS,
)
from lab.verdict_parts import (
    Row as Row,
)
from lab.verdict_parts import (
    by_rule as by_rule,
)
from lab.verdict_parts import (
    cell_line as cell_line,
)
from lab.verdict_parts import (
    goes as goes,
)
from lab.verdict_parts import (
    write_table as write_table,
)

#: The rules trade a line five to ten times a year and a fold is asked for thirty trades: so
#: the last five whole calendar years are the folds, the rule's trades pooled over its lines.
#: A fold is not a trial: nothing is picked from it, and the luck rung counts none.
FOLDS = folds.YEARS
#: Draws of the judged trades' pounds for the resampled drawdowns: they measure, never gate.
RESAMPLES = 1000
NO_FIGURE = "no author's figure is on file for the rule: no published result stands behind it"
#: The reproduce rung's other form (seat 215, 26 Nov): with no author's figure on file, the cell
#: is run again on the same bars and code and must give the identical verdict (`_determined`).
DETERMINED = "no author's figure: judged on determinism"
#: A rule trades a line five to ten times a year and wants 200 sessions to warm up: a line of
#: fewer bars than those and a year's trading has made no trade yet, which says nothing of the rule.
#: The year is counted inside the cell's window (L20: survivorship starts a cell late on a long
#: line); the warm-up may come from before it.
WINDOW_BARS = 252
MIN_BARS = 200 + WINDOW_BARS
#: A close that moves in a day by that day's pound, or one over it, to within this, on a line in
#: pounds, is a part of the line quoted in dollars (M3): a step under the price store's jump.
#: Units change between two sessions, so the day's OPEN stands at the same step: a session that
#: opens near the close before it and then falls has made its move itself (a crash), and is judged.
STEP = Decimal("0.03")
#: THE LADDER'S ONE SWITCH (R-RUNNER-225, 230; easing 6 of DECISIONS), on since ease-switch-on: a
#: hard fail (`stops`) or a first-rung FAIL stops a line; every other rung is graded.
EASED = True
#: EASING 6 AS REGISTERED, ITS ONE HOME: the hard fails, the only rungs whose FAIL stops a line
#: (the first's, whatever its mean; a failed reproduction, stress over its limit).
HARD_FAILS = ("first", "reproduce", "stress")
T_INCUBATE = Decimal(1)  #: a basket's mean this many standard errors above nothing, or over
WEAK = (Answer.THIN, Answer.DOUBT)  #: a scorecard's WEAK: neither a win nor a loss
UNSHUFFLED = (Answer.FAULT, Answer.THIN)  #: a first rung too short of trades to shuffle
#: THE ONE VERDICT RULE (R-RUNNER-435, L19), whether EASED or not: what a PASS is. The HARD gates
#: (the after-cost mean, the deflated Sharpe, the out-of-sample folds, the shuffle) stop no line
#: beyond HARD_FAILS and fail no basket (`basket_answer`: INCUBATE), yet must every one PASS for
#: a PASS, or a line's own answer is the least of them, its grade. The SOFT rungs are
#: then scored by `scorecard`: no FAIL and at most MAX_WEAK WEAK; and a yearly Sharpe above
#: SHARPE_STOP is a hard stop, whatever the rungs say. The luck rung is reported, never ruled.
HARD = ("first", "deflated", "folds", "shuffle")
SOFT = ("market", "regime", "stress")
LATER = ("luck", "deflated", "yearly", "reproduce", "folds", *SOFT, "shuffle", "plateau")
FIRST_FAILED = "NOT RUN: FIRST FAILED"
#: The rungs the scorecard reads: SOFT, the declared two-windows rung (graded like the weather
#: rung, so its DOUBT is a WEAK counted, never nowhere: O314) and a basket's retail rung.
SCORED = (*SOFT, rung_regimes.RUNG.name, "retail")
#: The rungs graded soft: SCORED, and the fit-with-the-book rung, added after (`ladder_parts`);
#: "fit" is `rung_fit.RUNG.name` (#2233), named here until it lands.
GRADED = (*SCORED, "fit")
#: The rungs a shuffle waits on: the hard gates before it and the yearly hard stop, none soft.
BEFORE_SHUFFLE = (*HARD[:-1], "yearly")
MAX_WEAK = 2
SHARPE_STOP = deflated.FLAG
Pair = tuple[Answer, str]
Judged = dict[str, Pair]  #: each rung's answer on a cell, and its reason
POOL_ASKS = ("folds", "regime", "shuffle", "plateau")  #: what a pooled line's pool judges


class TooYoung(ValueError):
    """TOO YOUNG: the line has too few bars to have made a trade; no answer, and no FAULT."""


class UnitStep(ValueError):
    """A line in pounds that steps by the pound's rate in a day: part of it is in dollars."""


def scorecard(answers: Sequence[Answer], yearly_sharpe: float) -> str:
    """STOP, PASS or FAIL over the rungs' answers: the one rule (MAX_WEAK, SHARPE_STOP)."""
    if yearly_sharpe > SHARPE_STOP:
        return "STOP"
    weak = sum(a in WEAK for a in answers)
    fails = any(a in (Answer.FAIL, Answer.FAULT) for a in answers)
    return "PASS" if not fails and weak <= MAX_WEAK else "FAIL"


def one_answer(rungs: Mapping[str, Answer], yearly_sharpe: float | None) -> str | None:
    """The cell's one answer: the least HARD gate short of PASS, else a SOFT rung's FAULT (a
    fault in the test, said as one), else the SOFT rungs' `scorecard`; None while unanswered."""
    if not set(HARD + SOFT) <= set(rungs):
        return None
    return answered(rungs, yearly_sharpe)


def answered(rungs: Mapping[str, Answer], yearly_sharpe: float | None, stop: bool = False) -> str:
    """THE ONE RULE on any row's rungs (a cell, a line stopped at a hard fail, a basket): the
    least HARD gate short of PASS; else a SCORED rung's FAULT (a fault in the test, said as one);
    else the `scorecard` of the SCORED rungs present; a row `stop`ped at a hard fail its scorecard
    would pass is FAIL."""
    if (least := _short(rungs)) is not None:
        return least.name
    scored = [said for name, said in rungs.items() if name in SCORED]
    card = Answer.FAULT.name if Answer.FAULT in scored else scorecard(scored, yearly_sharpe or 0.0)
    return Answer.FAIL.name if stop and card == Answer.PASS.name else card


def stops(rungs: Judged, t: Decimal | None) -> bool:
    """Whether a line stops at the rungs judged so far: a FAIL of a HARD_FAILS rung, the first's
    only on an after-cost mean `t` under nothing. Off, only a failed reproduction stopped one."""
    asked = HARD_FAILS if EASED else ("reproduce",)
    failed = {name for name in asked if name in rungs and rungs[name][0] is Answer.FAIL}
    return bool(failed - (set() if t is not None and t < 0 else {"first"}))


def _short(rungs: Mapping[str, Answer]) -> Answer | None:
    """The least HARD gate answered so far, where it is short of PASS; else None."""
    least = min((said for name, said in rungs.items() if name in HARD), default=Answer.PASS)
    return None if least is Answer.PASS else least


def judge(
    c: Cell,
    own: Sequence[Bar],
    beside: Line,
    held: Sequence[Bar],
    pounds: Rates,
    count: int,
    made: Sequence[Reproduction],
    pooled: Callable[[], Pooled],
    first: Verdict | None,
    surface: plateau.Surface | plateau.Fixed | None,
    among: Deflated | None,
    books: dict[Cell, Stressed] | None = None,
    pooled_line: bool = False,
) -> dict[str, Any]:
    """Every rung's answer with its reason, the rungs not run with theirs, the verdict's.
    A `pooled_line` (judged by its pool's five checks) is asked no folds, weather, shuffle or
    plateau: each said unrun, `pooled` never called, and the line has no answer of its own.
    The folds are the rule's, pooled over its lines: `pooled` is asked only when they are read.
    `first` the cell's first rung if run already; `surface` its rule at its settings, or FIXED,
    else built here (`_plateaued`); `among` its look (`_charged`); `books` keeps its stress book."""
    try:
        reproduce.settled(c.strategy, made)
    except ValueError as missed:  #: the rule as coded is not the author's: no verdict on ours
        return {"rungs": {"reproduce": [Answer.FAIL.name, str(missed)]}, "every": False}
    verdict = first or ready(c, own, pounds, made)
    one = _charged(c, verdict, count, among)
    rungs = named(verdict, one, c.strategy if EASED else None)
    if rungs["first"][0] == Answer.FAIL:  #: the first rung failed:
        return _stopped(verdict, {"first": rungs["first"]}, dict.fromkeys(LATER, FIRST_FAILED), one)
    said = _reproduced(c, own, pounds, verdict, made)  #: None: its author's figure is owed
    unrun, rungs = ({}, rungs | {"reproduce": said}) if said else ({"reproduce": NO_FIGURE}, rungs)
    if stops(rungs, verdict.t):  #: a hard fail: a verdict unlike its own re-run
        return _stopped(verdict, rungs, unrun, one)
    _beside(rungs, None if pooled_line else pooled, own, beside, held, pounds, made, verdict)
    rungs["stress"] = stress_answer([(c, own)], Settings(CAPITAL), pounds, made, books)
    if stops(rungs, verdict.t):  #: a hard fail: the shuffle is not run
        return _stopped(verdict, rungs, unrun, one)
    answer, left = _closing(c, own, pounds, verdict, surface, rungs, made, one, pooled_line)
    unrun |= left
    return {
        "trades": len(verdict.trades),
        "rungs": reported(rungs),
        "drawdown": drawdowns([t.gross - t.costs.total for t in verdict.trades], trials.name(c)),
        "holding": _held(verdict, own, beside, held, pounds, Settings(CAPITAL)),
        "unrun": unrun,
        "every": answer == Answer.PASS.name and gates(rungs),
    } | ({} if answer is None else {"answer": answer})


def _closing(
    c: Cell,
    own: Sequence[Bar],
    pounds: Rates,
    first: Verdict,
    surface: plateau.Surface | plateau.Fixed | None,
    rungs: Judged,
    made: Sequence[Reproduction],
    one: Deflated,
    pooled_line: bool,
) -> tuple[str | None, dict[str, str]]:
    """The shuffle and plateau rungs added last, the cell's one answer, and the rungs not run;
    a pooled line is asked neither, the pool judges them."""
    if pooled_line:
        return None, dict.fromkeys(POOL_ASKS, POOLED)
    if (last := shuffled(c, own, Settings(CAPITAL), pounds, rungs, made, EASED)) is not None:
        rungs["shuffle"] = last
    answer = one_answer({name: said for name, (said, _) in rungs.items()}, one.yearly)
    #: the plateau is no input of the one answer (neither HARD nor SCORED): it gates `every`
    return answer, _plateau_last(c, own, pounds, first, surface, rungs, answer)


def _beside(
    rungs: Judged,
    pooled: Callable[[], Pooled] | None,
    own: Sequence[Bar],
    beside: Line,
    held: Sequence[Bar],
    pounds: Rates,
    made: Sequence[Reproduction],
    first: Verdict,
) -> None:
    """The folds, market and weather rungs added to `rungs`; no `pooled` (a pooled line) asks
    neither the folds nor the weather."""
    if pooled is not None:
        rungs["folds"] = _folded(pooled)
    rungs["market"] = _marketed(market.judge(first, own, beside, held, pounds), beside, rungs)
    if pooled is not None:
        rungs["regime"] = _weathered(own, first, made)


def every(rungs: Judged) -> bool:
    """Every rung that gates passed: a rung only reported (`deflated.REPORTED`, the luck rung
    since L18) holds nothing back."""
    return all(a is Answer.PASS for n, (a, _) in rungs.items() if n not in deflated.REPORTED)


def gates(rungs: Judged) -> bool:
    """`every` for the one answer's cell: a GRADED rung's WEAK is left out, as it is the
    scorecard's and never stops a cell going forward; its FAIL still does."""
    return every({n: (a, why) for n, (a, why) in rungs.items() if n not in GRADED or a not in WEAK})


def _plateau_last(
    c: Cell,
    own: Sequence[Bar],
    pounds: Rates,
    first: Verdict,
    surface: plateau.Surface | plateau.Fixed | None,
    rungs: Judged,
    answer: str | None,
) -> dict[str, str]:
    """The plateau rung added to `rungs` last, its variants run only for a cell whose other
    rungs make it a PASS that `gates` lets forward (O406), as the plateau only ever holds a cell
    back: any other cell, unanswered too, has it said unrun. A surface handed in, or a rule with
    no settings, builds no variant and is judged whatever."""
    passed = answer == Answer.PASS.name and gates(rungs)
    if passed or surface is not None or _unranged(c.strategy):
        rungs["plateau"] = _plateaued(c, own, pounds, first, surface)
        return {}
    return {"plateau": "not asked: its other rungs are short of a PASS (O406)"}


def _unranged(rule: str) -> bool:
    """Whether the rule has no plateau to build (FIXED); a rule the book cannot place is judged,
    so the plateau says its FAULT."""
    try:
        return isinstance(plateau.of(rule, rulebook.specs(), {}), plateau.Fixed)
    except ValueError:  #: a variant no row makes: `_plateaued` names it as the plateau's FAULT
        return True


def _plateaued(
    c: Cell,
    own: Sequence[Bar],
    pounds: Rates,
    first: Verdict,
    surface: plateau.Surface | plateau.Fixed | None,
) -> Pair:
    """The plateau rung (L17) on the surface handed in, else on one built from the rule's
    variants, each run on the cell's own line, window and bars; a FAULT where it cannot be."""

    def tried(name: str) -> Verdict:
        return ready(Cell(name, c.line, c.start, c.end), own, pounds, ())

    try:
        built = surface or plateau.at(c.strategy, rulebook.specs(), first, tried)
        return plateau.judged(built)
    except ValueError as cannot:  #: a fault in the test, said as one with its reason
        return Answer.FAULT, f"the plateau could not be judged: {cannot}"


def basket_answer(
    basket: Verdict, rungs: Mapping[str, Answer], stressed: Answer, yearly: float | None
) -> str:
    """A basket's answer's name, by the one rule over the rungs it has (`rungs`: its own, the
    retail rung among them when read) and the stress it stands on: PASS only as `answered` says.
    EASED, EASING 6 AS REGISTERED: a basket short of that PASS whose after-cost mean is
    T_INCUBATE standard errors above nothing on enough trades and whose stress passed has no
    hard fail (HARD_FAILS), so every other rung is graded and reported and it is INCUBATE,
    never PASS; a soft rung's FAULT and the yearly stop are still said. Any other: `answered`'s."""
    full = {**rungs, "stress": stressed}
    strict = answered(full, yearly)
    t = basket.t if basket.answer in (Answer.PASS, Answer.FAIL) else None
    earns = EASED and t is not None and t >= T_INCUBATE and stressed is Answer.PASS
    if not earns or strict == Answer.PASS.name:
        return strict
    soft = answered({name: a for name, a in full.items() if name not in HARD}, yearly)
    return soft if soft in (Answer.FAULT.name, "STOP") else INCUBATE


def stress_answer(
    lines: Sequence[tuple[Cell, Sequence[Bar]]],
    settings: Settings,
    pounds: Rates,
    made: Sequence[Reproduction] = (),
    kept: dict[Cell, Stressed] | None = None,
) -> Pair:
    """The stress rung on a rule's lines as one book (a basket's, or a line's alone), each on its
    whole history behind the rule's reproductions; a FAULT where one cannot be asked. `kept`: each
    line's own book by its cell, read where held and added where made, so a line is stressed once
    (the workers hand theirs to the basket)."""
    kept = {} if kept is None else kept
    try:
        for c, own in lines:
            if c not in kept:
                kept[c] = stress.judge(replace(c, start=own[0].day), own, settings, pounds, made)
        return stress.pooled([kept[c] for c, _ in lines]).judged()
    except ValueError as cannot:  #: a fault in the test, said as one with its reason
        return Answer.FAULT, f"the stress scenarios could not be run: {cannot}"


def _held(
    one: Verdict, own: Sequence[Bar], beside: Line, held: Sequence[Bar], pounds: Rates, s: Settings
) -> str:
    """The strategy's figure beside the market's, held through the same window after the same
    costs; the market's own missing bar or rate is said in words, as the market rung says it."""
    try:
        return holding.beside(one, own, beside, held, pounds, s).row()
    except ValueError as why:
        return f"not shown: {why}"


def _marketed(against: market.Against, beside: Line, rungs: Judged) -> Pair:
    """The market rung's answer with its reason: the market's own missing day, or the first
    rung's THIN or FAULT, which it inherits, or the two betas."""
    if against.line is None or against.wide is None:
        return against.answer, against.fault or rungs["first"][1]
    return against.answer, (
        f"over {against.days} days, {against.wide.t:.2f} standard errors beyond "
        f"{against.wide.beta:.2f} of {beside.symbol}'s moves and {against.line.t:.2f} beyond "
        f"{against.line.beta:.2f} of its own line's; {rung.T_PASS} asked of both"
    )


def _stopped(
    first: Verdict, rungs: Judged, unrun: Mapping[str, str], one: Deflated
) -> dict[str, Any]:
    """A line stopped at a hard fail: the rungs judged so far, no shuffle, and the verdict the
    one rule's (`answered`) on them, never a PASS."""
    said = answered({name: a for name, (a, _) in rungs.items()}, one.yearly, stop=True)
    return {"trades": len(first.trades), "rungs": reported(rungs), "unrun": unrun} | {
        "every": False,
        "answer": said,
    }


def reported(rungs: Judged) -> dict[str, list[str]]:
    """Each rung's answer and reason for the results file: its grade where EASED (WEAK is a
    THIN or a DOUBT), else its answer's name."""
    return {
        name: ["WEAK" if EASED and answer in WEAK else answer.name, reason]
        for name, (answer, reason) in rungs.items()
    }


def drawdowns(pounds: Sequence[Decimal], name: str) -> dict[str, float]:
    """The judged trades' pounds drawn again with replacement, as many as were judged,
    RESAMPLES times from the trial's name; each draw's deepest fall from a high of the
    capital's pounds is taken as a part of the capital. Their median and 95th percentile,
    as plain numbers for the results file."""
    if not pounds:
        return {}
    rng = random.Random(name)  # noqa: S311 - a repeatable draw, not a secret
    falls: list[Decimal] = []
    for _ in range(RESAMPLES):
        equity = peak = CAPITAL
        deepest = Decimal(0)
        for won in rng.choices(pounds, k=len(pounds)):
            equity += won
            peak = max(peak, equity)
            deepest = max(deepest, peak - equity)
        falls.append(deepest / CAPITAL)
    falls.sort()
    return {
        "median": float(falls[(RESAMPLES - 1) // 2]),
        "p95": float(falls[(RESAMPLES - 1) * 95 // 100]),
    }


@dataclass
class Pool:
    """A rule's lines that could be judged, each with its bars and its first rung."""

    lines: list[tuple[Cell, Sequence[Bar]]]
    firsts: dict[Cell, Verdict]  #: each line's first rung, run once to know it can be
    data: str  #: the version of every line's bars, in every cell's key
    dollars: bool  #: a line in dollars is pooled: the rates of exchange are in every cell's key
    family: frozenset[str]  #: every trial of the rule the registers hold (`trials.family`)
    entered: dict[Cell, str]  #: each line's trial as it was entered: as asked, before `_resolve`
    folded: Pooled | None = None  #: pooled once, when first read
    failed: ValueError | None = None  #: why it could not be, told to every cell of the rule
    looks: dict[Cell, Deflated] | None = None  #: the lines judged as one set, once, when first read
    unlooked: ValueError | None = None  #: why they could not be, told to every cell of the rule

    def among(self, c: Cell) -> Deflated:
        """THE RULE'S FAMILY (L18, easing 1): the cell's line judged among its rule's lines,
        clustered, and charged every trial of the rule the registers hold
        (`deflated.judge_family`), never every line of every rule. A line is one trial under the
        name it was entered by and the one it is judged by (its first bar, its proxy), one look
        whatever its window (`trials.look`): a judged line already a trial (the proxy's own line)
        leaves the asked line a look of its own, so the count is never below the registers'."""
        if self.unlooked is not None:  #: remembered, as `fold` remembers its own
            raise self.unlooked
        try:
            if self.looks is None:  #: a line the sizing refused is no look of the rule's
                kept = {c: first for c, first in self.firsts.items() if first.refusal is None}
                looks = {trials.look(t): t for t in self.family}  #: one name a look
                asked = {c: trials.look(self.entered[c]) for c in kept}
                if strangers := sorted(set(asked.values()) - set(looks)):
                    raise ValueError(f"{strangers}: judged but never entered in a register")
                named = {c: trials.name(c) for c in kept}
                gone = {trials.look(n) for n in named.values()}  #: each judged under its own name
                gone |= {asked[c] for c, n in named.items() if trials.look(n) not in looks}
                family = {t for k, t in looks.items() if k not in gone} | set(named.values())
                judged = deflated.judge_family(list(kept.values()), frozenset(family))
                self.looks = dict(zip(kept, judged, strict=True))
        except ValueError as cannot:
            self.unlooked = cannot
            raise
        if c not in self.looks:  #: its line could not be read: an error row, never a crash
            raise ValueError(f"{trials.name(c)}: no first rung in its rule's pool, no look")
        return self.looks[c]

    def fold(self, pounds: Rates, made: Sequence[Reproduction] = ()) -> Pooled:
        """The lines folded by the last five whole years: once, a failure remembered."""
        if self.failed is not None:
            raise self.failed
        try:
            self.folded = self.folded or pool(self.lines, pounds, made)
        except ValueError as cannot:
            self.failed = cannot
            raise
        return self.folded


def _folded(pooled: Callable[[], Pooled]) -> Pair:
    """The folds rung: the rule's worst year, or a FAULT where its years cannot be had."""
    try:
        folded = pooled()
    except ValueError as cannot:  #: a fault in the test, said as one with its reason
        return Answer.FAULT, f"the folds could not be run: {cannot}"
    return folded.answer, folded.reason


def _charged(c: Cell, verdict: Verdict, count: int, among: Deflated | None) -> Deflated:
    """The look the verdict is charged: among its rule's family (L18, easing 1), always while
    EASED, a cell with none refused, never charged the whole register in the family's name
    (O314); not EASED, the question's `count` where no family is given."""
    if among is not None:
        return among
    if EASED:
        raise ValueError(f"{trials.name(c)}: no look among the {c.strategy} family to charge")
    return deflated.judge([verdict], count - 1)[0]


def ready(c: Cell, own: Sequence[Bar], pounds: Rates, made: Sequence[Reproduction]) -> Verdict:
    """The cell's first rung, or why the line waits: a step of units in it, too few bars for a
    trade on the line or inside the cell's window (whatever it scored, a few trades say nothing
    of the rule), a day with no rate."""
    _unstepped(c.line, own, pounds)
    if len(own) < MIN_BARS:
        raise TooYoung(f"{c.line.symbol}: {len(own)} bars, no trade yet; waits on {MIN_BARS}")
    inside = sum(c.start <= bar.day <= c.end for bar in own)
    if inside < WINDOW_BARS:
        raise TooYoung(
            f"{c.line.symbol}: {inside} bars in its window {c.start} to {c.end}, no trade yet; "
            f"waits on {WINDOW_BARS}"
        )
    reproduce.settled(c.strategy, made)  #: a figure on file but not reproduced refuses, kept or not
    now, line = cell.key(c, own), c.line
    facts = (line.currency, line.venue, line.leverage, line.factor, line.uk_tax)
    rates = [(d, r) for d, r in pounds.items() if d <= c.end and line.currency != "GBP"]
    code = (tape.rule_code(c.strategy), now.rung("lab.rung").code, now.data)  #: facts price a trade
    text = chr(10).join((*code, str(c), str(made), str(rates), str(Settings(CAPITAL)), str(facts)))
    return tape.remembered(
        text, lambda: rung.judge(cell.run(c, own), own, Settings(CAPITAL), pounds, made)
    )


def pool(
    lines: Sequence[tuple[Cell, Sequence[Bar]]], pounds: Rates, made: Sequence[Reproduction] = ()
) -> Pooled:
    """One rule's lines, each with its bars, folded by the last five whole years, the author's
    figure on file for the rule handed to every fold."""
    return folds.pool(lines, Settings(CAPITAL), pounds, FOLDS, made)


def _unstepped(line: Line, own: Sequence[Bar], pounds: Rates) -> None:
    """Refuse a line in pounds whose open and close both step by the pound's rate in a day, not
    named a real move."""
    named = {day for day, _ in line.real_moves}
    for before, after in zip(own, own[1:], strict=False):
        rate = pounds.get(after.day)
        if line.currency != "GBP" or rate is None or after.day in named:
            continue
        moved = [price / before.close for price in (after.open, after.close)]
        if any(all(abs(m / r - 1) <= STEP for m in moved) for r in (rate, 1 / rate)):
            raise UnitStep(
                f"{line.symbol}: on {after.day} the open and the close step by the pound's {rate} "
                "or its inverse, as a change of units; waits for the data lane to mend the bars "
                "or the master to name the move"
            )


def named(verdict: Verdict, one: Deflated, family: str | None = None) -> Judged:
    """The four rungs read from the trial's trades (`deflated.OWN`), each with its reason."""
    first = (
        f"{len(verdict.trades)} trades judged, their mean gain after every cost "
        f"({verdict.broker}) {_n(verdict.t)} standard errors above nothing; "
        f"{rung.MIN_TRADES} trades and {rung.T_PASS} asked{_unclosed(verdict)}"
    )
    of = "" if family is None else f" of the {family} family"
    why = {
        "first": first,
        "luck": f"its chance of {one.luck.chance:.2g}, times {one.luck.trials} trials{of}, is "
        f"{one.luck.corrected:.2g}; {luck.FAMILY} or under asked",
        "deflated": f"a deflated Sharpe of {one.deflated:.2f}; {deflated.PASS} passes and under "
        f"{deflated.FAIL} fails",
        "yearly": f"a yearly Sharpe of {_n(one.yearly)}; over {deflated.FLAG} is doubted",
    }
    if verdict.answer in (Answer.FAULT, Answer.THIN):  #: no rung has more to judge than the first
        why = dict.fromkeys(why, first)
    return {name: (answer, why[name]) for name, answer in one.rungs.items()}


def _unclosed(verdict: Verdict) -> str:
    """A buy still held at the window's end with no trade closed, named in the first rung's reason
    (EPON, 10 Dec: a rule that never sells read as a quiet line); else nothing."""
    if not verdict.trades or verdict.marked < len(verdict.trades):
        return ""
    bought, end = verdict.trades[0].held[0], verdict.key.cell.end
    return f"; bought {bought}, still held at {end}: no trade closed"


def shuffled(
    c: Cell,
    own: Sequence[Bar],
    settings: Settings,
    pounds: Rates,
    rungs: Judged,
    made: Sequence[Reproduction],
    graded: bool = False,
) -> Pair | None:
    """The shuffle rung, run last and only on a trial that passed every rung it waits on
    (BEFORE_SHUFFLE, no soft rung among them): any other is given the least of their answers and
    told it was not run, since a shuffle costs a hundred runs; `graded` (EASED) runs it on every
    trial that reaches it but one whose first rung is UNSHUFFLED, which keeps the least answer, as
    a trial of under two trades has no share to fail (O314). A trial short of a rung it waits on
    (the folds, behind an author's result) has no verdict to shuffle."""
    before = {name: rungs[name][0] for name in BEFORE_SHUFFLE if name in rungs}
    if len(before) < len(BEFORE_SHUFFLE):
        return None
    name, least = min(before.items(), key=lambda one: one[1])
    if before["first"] in UNSHUFFLED:  #: too few trades to judge: THIN, never a FAIL (O314)
        graded = False
    if least is not Answer.PASS and not graded:
        return least, (
            f"not run: its {shuffle.SHUFFLES} shuffles are kept for a trial that passed every "
            f"rung before it, and {name} answered {least.name}"
        )
    share = shuffle.share(c, own, settings, pounds, made)
    return (
        Answer.PASS if share <= shuffle.SHARE else Answer.FAIL,
        f"{shuffle.SHUFFLES} shuffles of its days, its share among them {shuffle.said(share)}; "
        f"{shuffle.SHARE} or under passes",
    )


def _reproduced(
    c: Cell, own: Sequence[Bar], pounds: Rates, verdict: Verdict, made: Sequence[Reproduction]
) -> Pair | None:
    """The reproduce rung in the form that judged it: the author's figures, each reproduced
    (`reproduce.settled` refused any that was not); with none on file, `_determined`, but only
    for a rule no author's test binds (`published_epon.TESTED`): one that binds waits, None."""
    if out := reproduce.missed(made):
        return Answer.DOUBT, f"not reproduced, so never promoted: {out}"
    if made:
        said = "; ".join(f"{m.figure.hand.value} result, {m.figure.source}" for m in made)
        return Answer.PASS, f"reproduced: {said}"
    test = TESTED.get(c.strategy)
    return None if test is not None and test.candidate else _determined(c, own, pounds, verdict)


def _determined(c: Cell, own: Sequence[Bar], pounds: Rates, verdict: Verdict) -> Pair:
    """The reproduce rung where no author's figure is on file (DETERMINED): the cell and its
    first rung run again on the same bars and code, PASS only on the identical verdict."""
    again = ready(c, own, pounds, ())
    said = "the identical verdict" if again == verdict else "another verdict"
    why = (
        f"{DETERMINED}: run again on the same bars and code, it gave {said}, "
        f"{len(again.trades)} trades at {_n(again.t)} standard errors"
    )
    if again == verdict:
        return Answer.PASS, why
    return Answer.FAIL, f"{why}, against {len(verdict.trades)} at {_n(verdict.t)} first"


def _weathered(own: Sequence[Bar], verdict: Verdict, made: Sequence[Reproduction]) -> Pair:
    """The regime rung: the priced trades judged apart in the up and the down days they were
    bought on, or a FAULT where the weather cannot be named."""
    try:
        said = rung_regimes.by_weather(
            verdict.key.rung(rung_regimes.__name__), verdict.trades, weather.named(own), made
        )
    except ValueError as cannot:  #: a fault in the test, said as one with its reason
        return Answer.FAULT, f"the weather could not be named: {cannot}"
    return said.answer, said.words()


def _n(number: Decimal | float | None) -> str:
    return "no" if number is None else f"{number:.2f}"


#: THE FIVE CHECKS (DECISIONS, 12 Dec, "five checks and a paper trial"): the one rule over five
#: named answers. Each bar is a number here, once; the reads below take a book's dated daily gains.
FIVE = ("costs", "luck", "years", "market", "survival")
LUCK_T = 3.16  #: the mean day, in standard errors above nothing, that passes luck
LUCK_CHANCE = 0.05  #: the chance over every rule tried that luck's bar leaves
TRIAL_T = 2.0  #: luck from here to its bar is the paper trial
YEAR_T = 2.0  #: a whole year this many standard errors below nothing fails the years
WHOLE_YEAR_DAYS = 240  #: gains a calendar year must hold to be whole
YEARS_READ = 5
Gains = Sequence[tuple[date, float]]  #: a book's gain on each day, after costs


def _t(gains: Sequence[float]) -> float:
    """The mean day in standard errors; nothing when too short or flat to say."""
    if len(gains) < 2 or (spread := stdev(gains)) == 0:
        return 0.0
    return mean(gains) / (spread / math.sqrt(len(gains)))


def luck_bar(tried: int) -> float:
    """The higher of LUCK_T and the figure that leaves LUCK_CHANCE over `tried` rules."""
    if tried < 1:
        raise ValueError(f"the count of rules tried is {tried}: at least the rule itself")
    return max(LUCK_T, NormalDist().inv_cdf(1 - LUCK_CHANCE / tried))


def luck_answer(gains: Gains, tried: int) -> Answer:
    """PASS at the bar, DOUBT from TRIAL_T to it (the paper trial), else FAIL."""
    t = _t([gain for _, gain in gains])
    return Answer.PASS if t >= luck_bar(tried) else Answer.DOUBT if t >= TRIAL_T else Answer.FAIL


def years_answer(gains: Gains) -> Answer:
    """The last five whole years together above nothing, none YEAR_T errors or more below."""
    by_year: dict[int, list[float]] = {}
    for day, gain in gains:
        by_year.setdefault(day.year, []).append(gain)
    whole = [by_year[y] for y in sorted(by_year) if len(by_year[y]) >= WHOLE_YEAR_DAYS]
    if len(whole) < YEARS_READ:
        return Answer.THIN
    last = whole[-YEARS_READ:]
    together = sum(sum(year) for year in last) > 0
    return Answer.PASS if together and all(_t(y) > -YEAR_T for y in last) else Answer.FAIL


def five_checks(
    answers: Mapping[str, Answer], yearly_sharpe: float, reproduced: bool = True
) -> str:
    """PASS (all five), INCUBATE (all five, luck a DOUBT: the paper trial) or FAIL. THIN, FAULT,
    a re-run that differs and a yearly Sharpe over SHARPE_STOP never pass; a sixth is refused."""
    if set(answers) != set(FIVE):
        raise ValueError(f"the five checks are {FIVE}: given {tuple(answers)}")
    if yearly_sharpe > SHARPE_STOP or not reproduced:
        return Answer.FAIL.name
    rest = {name: said for name, said in answers.items() if name != "luck"}
    if any(said is not Answer.PASS for said in rest.values()):
        return Answer.FAIL.name
    return {Answer.PASS: "PASS", Answer.DOUBT: INCUBATE}.get(answers["luck"], Answer.FAIL.name)
