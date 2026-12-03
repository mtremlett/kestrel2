"""basket - THE LADDER'S BASKET (EASING 2, R-RUNNER-225, 227): a rule judged on all its lines
pooled as one portfolio at the desk's sizing, beside each line reported as it is.

The lines' priced trades (each line's first rung, sized by the desk's sizer from the one capital
number) are taken together as one trial of the rule: the first rung's own rule on the pooled
after-cost gains, the luck and the deflated Sharpe charged the set's baskets, one look a rule
(L18). A line too thin to be judged alone adds its trades to the basket. Only the ladder's
EASED switch (`lab/verdict.py`) asks for it; the row it gives stands among the rule's
lines in the table, and it is the row that decides (O193): `lab/promotion.py` takes no other
row. Easing 2 changes what is judged, never which rungs: every rung asked of a line (ASKED: the
rule's pooled folds, the shuffle, the plateau, reproduction and each declared rung among them) is
asked of the basket. Each rung has
ONE source: its own (first, luck, deflated, yearly) from its pooled trades, retail from its
market, stress the least of its lines', the rest the ladder's (`LadderRungs`, which can name no
other). One not said is listed UNRUN, and a basket with a rung unrun goes nowhere.

THE RETAIL RUNG (EASING 4, R-RUNNER-225, 229): does the basket beat simply holding its market,
on risk, as one retail trader would feel it?

The basket's days (its lines pooled, as above) and the market's days over the same
stretch, each a part of the capital, oldest first. Each is compounded into its STANDING: the
return over the stretch, the WORST FALL (the deepest drop of the compounded value from its
highest, as a part of that high) and the Sharpe (the mean of a day over its sample deviation; a
ratio, so a year's scale cancels between the two).

PRE-REGISTERED AND FROZEN (docs/DECISIONS.md, R-RUNNER-225, easing 4). PASS when the basket's
Sharpe is at least the market's, OR its return is at least KEEPS (80%) of the market's and its
worst fall at most FALL (60%) of the market's. Otherwise FAIL: the rung has a bar, not a doubt.
A basket that loses a little but falls half as far passes; one that matches the market's return
with its whole fall fails unless it matches its Sharpe as well.

FAILING FAIRLY (LAD-06). No day is a FAULT in the test; under MIN_TRADES days, THIN, never a
fail. Refused loudly: series of different lengths; a series with no spread (no Sharpe to read).

THE DAYS (`days`). The market's day is its close over the close before, in pounds at each day's
rate. The basket's day is the pounds its trades sold that day made after every cost, a part of the
capital (0 on a day none sold). Both run over the market's bars from the basket's first buy to its
last sale. The basket sits in cash between trades, which its fall and its return show fairly.

BEHIND THE LADDER'S ONE SWITCH. `grade` gives its answer only while `lab/verdict.py`'s EASED is
on, and None while off, so nothing else changes; `row` reads it. It lives here, never as a
`rung_*` module, because it reads the market's days, which the registry's rung (handed the first
rung's verdict alone) is not given (rungs-each-rung: no rung module off the ladder's path).
"""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, fields, replace
from datetime import date
from decimal import Decimal
from statistics import fmean, stdev
from typing import Any

from desk.command import CAPITAL
from desk.lines import Line
from desk.store import Bar
from lab import deflated, rung, verdict
from lab.cell import Cell
from lab.ladder_parts import UNWIRED
from lab.rung import MIN_TRADES, Answer, Rates, Verdict

KEEPS = 0.8  #: the part of the market's return the basket must keep, if it is to pass on risk
FALL = 0.6  #: the part of the market's worst fall the basket may take, if it is to pass on risk


@dataclass(frozen=True)
class Standing:
    """A series of days compounded: what it made, how far it fell, how steadily."""

    made: float  #: the return over the stretch
    fall: float  #: the worst fall, a part of the high it fell from
    sharpe: float  #: the mean day over its sample deviation


def standing(days: Sequence[float]) -> Standing:
    """The days' compounded return, worst fall and Sharpe; at least two days, with a spread."""
    if len(days) < 2:
        raise ValueError(f"{len(days)} days: a standing needs two")
    spread = stdev(days)
    if not spread:
        raise ValueError(f"{len(days)} days all of {days[0]}: no spread to read a Sharpe by")
    value = high = 1.0
    fall = 0.0
    for day in days:
        value *= 1 + day
        high = max(high, value)
        fall = max(fall, 1 - value / high)
    return Standing(value - 1, fall, fmean(days) / spread)


def beats(basket: Standing, market: Standing) -> bool:
    """The one decision: the market's Sharpe matched, or 80% of its return for 60% of its fall."""
    on_risk = basket.made >= KEEPS * market.made and basket.fall <= FALL * market.fall
    return basket.sharpe >= market.sharpe or on_risk


def judge(basket: Sequence[float], market: Sequence[float]) -> tuple[Answer, str]:
    """The rung's answer on the basket's days and the market's, paired, with its reason."""
    if len(basket) != len(market):
        raise ValueError(f"{len(basket)} basket days beside {len(market)} of the market's")
    if not basket:
        return Answer.FAULT, "no day of the basket to set beside its market"
    if len(basket) < MIN_TRADES:
        return Answer.THIN, f"{len(basket)} days: under {MIN_TRADES} the market is not beaten"
    ours, theirs = standing(basket), standing(market)
    why = (
        f"basket {ours.made:.1%} return, {ours.fall:.1%} worst fall, Sharpe {ours.sharpe:.3f}; "
        f"market {theirs.made:.1%}, {theirs.fall:.1%}, {theirs.sharpe:.3f}; its Sharpe, or "
        f"{KEEPS:.0%} of its return with {FALL:.0%} of its fall, asked"
    )
    return (Answer.PASS if beats(ours, theirs) else Answer.FAIL), why


@dataclass(frozen=True)
class Against:
    """The market a basket is set beside: its line, its bars oldest first, the rates."""

    line: Line
    bars: Sequence[Bar]
    rates: Rates


def days(basket: Verdict, against: Against) -> tuple[list[float], list[float]]:
    """The basket's days and its market's, paired, over the market's bars from the basket's first
    buy to the bar its last sale is booked to; a sale on a day the market is shut lands on its
    next bar, and one after its last bar is refused."""
    open_on = [b.day for b in against.bars]

    def booked(day: date) -> date:
        """The market's first bar on or after a sale's day: a London line on a US proxy sells
        on a UK bank holiday with New York open, and its pounds land on ISF's next bar."""
        at = bisect_left(open_on, day)
        if at == len(open_on):
            raise ValueError(f"{against.line.symbol} has no bar on or after {day}, a day of a sale")
        return open_on[at]

    first = min(p.held[0] for p in basket.trades)
    last = max(booked(p.held[1]) for p in basket.trades)
    bars = [b for b in against.bars if first <= b.day <= last]
    sold = {b.day: Decimal(0) for b in bars}
    for p in basket.trades:
        sold[booked(p.held[1])] += (p.gross - p.costs.total) / CAPITAL
    marks = [b.close * rung.rate(against.line, against.rates, b.day) for b in bars]
    market = [float(now / was - 1) for was, now in zip(marks, marks[1:], strict=False)]
    return [float(sold[b.day]) for b in bars[1:]], market


def grade(basket: Verdict, against: Against) -> tuple[Answer, str] | None:
    """The rung's answer on a pooled basket while EASED (None while not); a basket the first rung
    could not judge gives that answer, which it inherits; a market whose bars end before the last
    sale (or that holds none) is stale: the rung is FAULT, naming its last bar and the sale."""
    if not verdict.EASED:
        return None
    if basket.answer in (Answer.FAULT, Answer.THIN):
        return basket.answer, "the first rung found too few trades, or none, to set beside it"
    end = against.bars[-1].day if against.bars else "nowhere, none held"
    sold = max(p.held[1] for p in basket.trades)
    if not against.bars or against.bars[-1].day < sold:  #: stale: the rung's gap, never a crash
        return Answer.FAULT, f"{against.line.symbol}'s bars end {end}, before a sale on {sold}"
    return judge(*days(basket, against))


NAME = ("BASKET", "all lines pooled")  #: the line and the venue of a basket's cell in the table


@dataclass(frozen=True)
class LadderRungs:
    """The rungs the ladder runs for a rule and hands its basket, each an answer and its reason:
    all of them or none, and no rung of the basket's own can be named here. `declared` are the
    rungs the `rung_*` modules declare (`rung.found`), every one named and no other, judged as a
    line's are (`ladder_parts._declared`): each gates `every`, none changes the answer."""

    folds: tuple[Answer, str]  #: the rule's worst fold, its lines pooled
    shuffle: tuple[Answer, str]
    market: tuple[Answer, str]
    regime: tuple[Answer, str]
    reproduce: tuple[Answer, str]  #: a FAIL is a hard fail: the basket's answer is FAIL
    plateau: tuple[Answer, str]  #: a plateau's centre, never a lone peak (canon B6)
    declared: Mapping[str, tuple[Answer, str]]

    def __post_init__(self) -> None:
        if set(self.declared) != set(DECLARED):
            raise ValueError(f"the declared rungs are {DECLARED}; handed {sorted(self.declared)}")


DECLARED = tuple(one.name for one in rung.found()[0])  #: as a line's: none is set aside
#: The rungs a basket's row must say beside its own (first, luck, deflated, yearly) to decide.
ASKED = (
    *(f.name for f in fields(LadderRungs) if f.name != "declared"),
    *DECLARED,
    "stress",
    "retail",
)
NOT_GIVEN = "not handed to the basket: nothing is decided without it"


def pool(lines: Sequence[Verdict]) -> Verdict:
    """The lines' first-rung verdicts as one: every priced trade together, the first rung's rule
    read on their gains, the window from the earliest start to the latest end."""
    if not lines:
        raise ValueError("a basket needs a line to pool; none was given")
    first = lines[0].key.cell
    if {v.key.cell.strategy for v in lines} != {first.strategy}:
        raise ValueError(
            f"a basket is one rule's lines; given {[v.key.cell.strategy for v in lines]}"
        )
    window = Cell(
        first.strategy,
        first.line,
        min(v.key.cell.start for v in lines),
        max(v.key.cell.end for v in lines),
    )
    priced = tuple(p for v in lines for p in v.trades)
    key = replace(lines[0].key, cell=window)
    return replace(rung.verdict(key, priced), key=key, reproduced=lines[0].reproduced)


def row(
    tag: int | str,
    rule: str,
    lines: Sequence[Verdict],
    looks: int,
    stressed: Answer,
    against: Against | None = None,
    ran: LadderRungs | None = None,
) -> dict[str, Any]:
    """The basket's line of the results file: its answer, the rungs read from its pooled trades
    and its reasons, charged `looks` trials, the set's baskets. `stressed` is the
    stress answer the basket stands on: the least of its lines'. `against`
    is the market it is set beside: while EASED the retail rung (`grade`) is read. `ran` are
    the rungs the ladder ran for it, read by the one rule beside its own, the stress it stands on
    said with them; a reproduction that failed is FAIL. Each of ASKED not said is listed unrun."""
    basket = pool(lines)
    (one,) = deflated.judge([basket], looks - 1)  #: every other basket of the set
    rungs = verdict.named(basket, one)  #: its trials the set's baskets, no family's
    if against is not None and (retail := grade(basket, against)) is not None:
        rungs["retail"] = retail
    if ran is not None:
        rungs |= {f.name: getattr(ran, f.name) for f in fields(ran) if f.name != "declared"}
        rungs["stress"] = (stressed, "the least of its lines' stress")
    answers = {name: said for name, (said, _) in rungs.items()}
    answer = verdict.basket_answer(basket, answers, stressed, one.yearly)
    if ran is not None and ran.reproduce[0] is Answer.FAIL:  #: a hard fail, whatever else is said
        answer = Answer.FAIL.name
    if ran is not None:  #: after the answer: a declared rung gates `every`, as on a line
        rungs |= ran.declared
    waiting = rung.found()[1]  #: modules declaring no rung: unrun on a line, unrun on a basket
    unwired = {"unwired": f"{UNWIRED}: {', '.join(waiting)}"} if waiting else {}
    return {
        "set": tag,
        "cell": [rule, *NAME],
        "trials": looks,
        "trades": len(basket.trades),
        "rungs": verdict.reported(rungs),
        "unrun": {name: NOT_GIVEN for name in ASKED if name not in rungs} | unwired,
        "every": answer == Answer.PASS.name and verdict.gates(rungs),  #: as a cell's
        "answer": answer,
    }
