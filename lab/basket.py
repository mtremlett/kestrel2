"""basket - THE LADDER'S BASKET (EASING 2, R-RUNNER-225, 227): a rule judged on all its lines
pooled as one portfolio at the desk's sizing, beside each line reported as it is.

The lines' priced trades (each line's first rung, sized by the desk's sizer from the one capital
number) are one trial of the rule: the first rung's own rule on the pooled after-cost gains, the
luck and the deflated Sharpe charged the set's baskets, one look a rule (L18). A line too thin to be
judged alone adds its trades to the basket. Only the ladder's EASED switch (`lab/verdict.py`) asks
for it; its row stands among the rule's lines in the table and is the row that decides (O193).

EVERY RUNG A LINE IS ASKED (easing 2 changes what is judged, never which rungs). `asked` reads them
from where each is declared. The basket reads its own from its pooled trades and its market; the
rest (`handed`) only the ladder runs, and hands in a `LadderRungs`, which can name no other (a
rung that reads the trades alone is read on the pooled trades, `read_off`). One not said is listed
unrun, so the basket goes nowhere; a hard fail stops it (`verdict.stops`).

THE RETAIL RUNG (EASING 4, R-RUNNER-225, 229): does the basket beat simply holding its market, on
risk, as one retail trader would feel it? The basket's days and the market's, each a part of the
capital, are compounded into a STANDING: the return, the WORST FALL (the deepest drop from the
highest value, as a part of it) and the Sharpe. PRE-REGISTERED AND FROZEN (R-RUNNER-225): PASS when
the basket's Sharpe is at least the market's, OR its return is at least KEEPS (80%) of the market's
and its worst fall at most FALL (60%) of it. Otherwise FAIL: a bar, not a doubt. No day is a
FAULT; under MIN_TRADES days, THIN. Refused loudly: series of different lengths, or no spread.

THE DAYS (`days`). The market's day is its close over the close before, in pounds at each day's
rate. The basket's day is what its holdings gained that day, marked close over close (first day
from the buy's fill, last to the sale's, each leg's costs on its own day: `ladder_parts.marked`),
a part of the capital. BEHIND THE LADDER'S ONE SWITCH: `grade` answers only while EASED is on.
It lives here, never as a `rung_*` module: it reads the market's days (rungs-each-rung).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from statistics import fmean, stdev
from typing import Any

from desk import venues
from desk.command import CAPITAL
from desk.lines import Line
from desk.store import Bar
from lab import batch, deflated, ladder_parts, rung, verdict
from lab.cell import Cell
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
    """The days' compounded return, worst fall and Sharpe; at least two days, with a spread.
    A day at or under -100% is refused by name: no book of one capital loses all it holds."""
    if lost := [day for day in days if day <= -1]:
        raise ValueError(
            f"a day of {lost[0]:.1%}: a book of one capital never falls past all it holds"
        )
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
    """The market a basket is set beside: its line, bars oldest first, rates."""

    line: Line
    bars: Sequence[Bar]
    rates: Rates
    book: Mapping[date, Decimal]  #: the basket's pounds each day it held, marked to the close


class Hole(ValueError):
    """A session of the market's venue that a sale is booked to, without the market's bar."""


def days(against: Against, lines: int) -> tuple[list[float], list[float]]:
    """Each of the basket's `lines` holds CAPITAL over `lines` of the one capital, so a day's pounds
    (`against.book`) are a part of that part. The basket's days and its market's, paired, from the
    bar before the first day to the last day's booked session: the first of the market's venue on
    or after it (`venues.sessions`). No bar for it, or before the first, is a `Hole`; one past the
    market's last, refused."""
    held = {b.day for b in against.bars}

    def booked(day: date) -> date:
        """A London line on a US proxy holds on a UK bank holiday with New York open: its pounds
        land on ISF's next session, which must hold ISF's bar."""
        on = venues.sessions(against.line.venue, day, day + timedelta(10))[0]
        if not against.bars or on > against.bars[-1].day:
            raise ValueError(f"{against.line.symbol} has no bar on or after {day}, a day held")
        if on not in held:
            raise Hole(f"{against.line.symbol} holds no bar on {on}, a session a day is booked to")
        return on

    first = min(against.book)
    last = max(booked(day) for day in against.book)
    bars = [b for b in against.bars if b.day <= last]
    if not (before := [i for i, b in enumerate(bars) if b.day < first]):
        raise Hole(f"{against.line.symbol} holds no bar before {first}, the day marked from")
    bars = bars[before[-1] :]
    sold = {b.day: Decimal(0) for b in bars}
    for day, pounds in against.book.items():
        sold[booked(day)] += pounds / (CAPITAL * lines)
    marks = [b.close * rung.rate(against.line, against.rates, b.day) for b in bars]
    market = [float(now / was - 1) for was, now in zip(marks, marks[1:], strict=False)]
    return [float(sold[b.day]) for b in bars[1:]], market


def grade(basket: Verdict, against: Against, lines: int) -> tuple[Answer, str] | None:
    """The rung's answer on a pooled basket while EASED (None while not); one the first rung could
    not judge inherits that answer; a stale market or a `Hole` in it is named: FAULT."""
    if not verdict.EASED:
        return None
    if basket.answer in (Answer.FAULT, Answer.THIN):
        return basket.answer, "the first rung found too few trades, or none, to set beside it"
    end = against.bars[-1].day if against.bars else "nowhere, none held"
    sold = max(p.held[1] for p in basket.trades)
    if not against.bars or against.bars[-1].day < sold:  #: stale: the rung's gap, never a crash
        return Answer.FAULT, f"{against.line.symbol}'s bars end {end}, before a sale on {sold}"
    try:
        return judge(*days(against, lines))
    except Hole as hole:  #: a named hole leaves the rung FAULT, never the next bar
        return Answer.FAULT, str(hole)


NAME = ("BASKET", "all lines pooled")  #: the line and venue of a basket's cell, its window after
PLATEAU = "plateau"  #: the plateau rung (L17), as `verdict.judge` names it on a line
RETAIL = "retail"  #: the basket's own rung beside its market (`grade`, rung 12 of the map)
NOT_SAID = "not judged on the basket: nothing goes forward without it"


def asked() -> tuple[str, ...]:
    """Every rung a line's row says, read from where each is declared, and the retail rung."""
    declared, _ = rung.found(ladder_parts.RUNGS)
    ladder = (*verdict.HARD, *verdict.SCORED, *verdict.HARD_FAILS, PLATEAU)
    return tuple(dict.fromkeys((*deflated.OWN, *ladder, *(one.name for one in declared))))


def handed() -> tuple[str, ...]:
    """The rungs asked that only the ladder runs: all but those read off the pooled trades and
    the retail rung, read off its market."""
    return tuple(name for name in asked() if name not in (*deflated.OWN, RETAIL))


def read_off(lines: Sequence[Verdict]) -> tuple[tuple[str, tuple[Answer, str]], ...]:
    """Each declared rung that reads the priced trades alone (no `redrawn`, the bars and rates of
    one line), read on the lines' pooled trades, for the ladder to hand its basket (O215)."""
    pooled = pool(lines)
    declared = rung.found(ladder_parts.RUNGS)[0]
    return tuple((one.name, one.read(pooled)) for one in declared if one.redrawn is None)


@dataclass(frozen=True)
class LadderRungs:
    """The rungs the ladder ran for a rule and hands its basket, each its name, answer and
    reason: only rungs of `handed`, each once; never one the basket reads itself."""

    said: tuple[tuple[str, tuple[Answer, str]], ...]

    def __post_init__(self) -> None:
        names = [name for name, _ in self.said]
        if set(names) - set(handed()) or len(set(names)) != len(names):
            raise ValueError(f"the ladder may hand a basket only {handed()}, each once: {names}")


def pool(lines: Sequence[Verdict]) -> Verdict:
    """The lines' first-rung verdicts as one: every priced trade, the first rung's rule read on
    their gains, the window from the earliest start to the latest end."""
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
    against: Against | None,
    ran: LadderRungs,
) -> dict[str, Any]:
    """The basket's line of the results file: its answer, the rungs read from its pooled trades
    and its reasons, charged `looks` trials, the set's baskets. `stressed` is the least of its
    lines' stress answers; `against` the market it is set beside (while EASED, the retail rung);
    `ran` the rungs the ladder ran for it. Each asked not said is listed unrun; a hard fail
    (`verdict.stops`) is FAIL by the one rule, as a line's."""
    basket = pool(lines)
    (one,) = deflated.judge([basket], looks - 1)  #: every other basket of the set
    rungs = verdict.named(basket, one) | dict(ran.said)  #: its trials the set's baskets
    if against is not None and (retail := grade(basket, against, len(lines))) is not None:
        rungs[RETAIL] = retail
    if rungs.get("stress", (stressed, ""))[0] is not stressed:
        raise ValueError(f"a basket stands on {stressed} stress, handed {rungs['stress']}")
    answers = {name: said for name, (said, _) in rungs.items()}
    if verdict.stops(rungs | {"stress": (stressed, "")}, basket.t):
        answer = verdict.answered(answers | {"stress": stressed}, one.yearly, stop=True)
    else:
        answer = verdict.basket_answer(basket, answers, stressed, one.yearly)
    unrun = {name: NOT_SAID for name in asked() if name not in rungs}
    if waiting := rung.found(ladder_parts.RUNGS)[1]:  #: as a line's (`ladder_parts._declared`)
        modules = ", ".join(name.rpartition(".")[2] for name in waiting)
        unrun["unwired"] = f"{ladder_parts.UNWIRED}: {modules}"
    return {
        "set": tag,
        "cell": [rule, *NAME, *batch.row(basket.key.cell)[3:]],  #: a cell's shape, its window
        "trials": looks,
        "trades": len(basket.trades),
        "rungs": verdict.reported(rungs),
        "unrun": unrun,
        "every": answer == Answer.PASS.name and verdict.gates(rungs),  #: as a cell's
        "answer": answer,
    }
