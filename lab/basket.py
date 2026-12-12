"""basket - THE LADDER'S BASKET (EASING 2, R-RUNNER-225, 227): a rule judged on all its lines
pooled as one portfolio at the desk's sizing, beside each line reported as it is.

The lines' priced trades (each line's first rung, sized by the desk's sizer from the one capital
number) are one trial of the rule: the first rung's own rule on the pooled after-cost gains, the
luck and the deflated Sharpe charged the set's baskets, one look a rule (L18). Only the ladder's
EASED switch (`lab/verdict.py`) asks for it; its row is the row that decides (O193).

THE FIVE CHECKS (his 12 Dec, `verdict.FIVE`) ARE ALL IT IS ASKED (`asked`): costs at twice, luck and
the last five years on the market's marked days, the market, and survival (the lesser of the stress
and the resampled book, `survival`). Every other rung, read off its pooled trades (`read_off`) or
handed in a `LadderRungs`, is shown as information and holds nothing back; too few trades, a fault
and the yearly stop are said as they are.

THE RETAIL RUNG (EASING 4, R-RUNNER-225, 229): does the basket beat simply holding its market, on
risk, as one retail trader would feel it? The basket's days and the market's, each a part of the
capital, are compounded into a STANDING: the return, the WORST FALL (the deepest drop from the
highest value, as a part of it) and the Sharpe. PRE-REGISTERED AND FROZEN (R-RUNNER-225): PASS when
the basket's Sharpe is at least the market's, OR its return is at least KEEPS (80%) of the market's
and its worst fall at most FALL (60%) of it. Otherwise FAIL: a bar, not a doubt. No day is a
FAULT; under MIN_TRADES days, THIN. Refused loudly: series of different lengths, or no spread.

THE DAYS (`days`). The market's day is its close over the close before, in pounds at each day's
rate. The basket's day is what its holdings gained that day, marked close over close (first day
from the buy's fill, last to the sale's, each leg's costs on its own day: `marked`), a part of
the capital. `grade` answers only while EASED is on; it is no `rung_*` module (rungs-each-rung).
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from statistics import fmean, stdev
from typing import Any

from desk import venues
from desk.command import CAPITAL
from desk.lines import Line
from desk.orders import HOLDINGS, Leg
from desk.store import Bar
from lab import batch, book_fall, deflated, folds, ladder_parts, rung, rung_costs, verdict, weather
from lab.cell import Cell
from lab.market import fit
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
    lines: tuple[tuple[Line, Sequence[Bar]], ...] = ()  #: the rule's own lines, each its bars
    weathered: bool = False  #: the rule is judged in its weather: only the days it held count


class Hole(ValueError):
    """A session of the market's venue that a sale is booked to, without the market's bar."""


def walk(
    lines: Iterable[tuple[Verdict, Sequence[Bar]]], pounds: Rates
) -> Iterator[list[tuple[date, Decimal]]]:
    """Each priced trade of the lines, a trade at a time: its pounds on each day it was held, marked
    to each close, the first day from the buy's fill, the last to the sale's, each leg's costs on
    its own day; its days add to its gain after costs. A day of a trade its line holds no bar for
    is refused by name. The one way a trade is marked (`marked`, `survival`)."""
    for first, own in lines:
        line, held = first.key.cell.line, [bar.day for bar in own]
        for p in first.trades:
            buy, sale = p.held
            run = held[bisect_left(held, buy) : bisect_right(held, sale)]
            if run[:1] != [buy] or run[-1:] != [sale]:
                raise ValueError(f"{line.symbol} holds no bar on {buy} or {sale}, a trade's day")
            price = p.paid / (p.shares * rung.rate(line, pounds, buy))
            bought = rung.leg(line, pounds, p.shares, Leg.BUY, price, buy)[1].total
            at = (
                own[bisect_left(held, day)].close * rung.rate(line, pounds, day) for day in run[:-1]
            )
            worth = [p.paid, *(p.shares * value for value in at), p.received]
            made = {
                day: now - before
                for day, now, before in zip(run, worth[1:], worth[:-1], strict=False)
            }
            made[buy] -= bought
            made[sale] -= p.costs.total - bought
            yield list(made.items())


def marked(
    lines: Iterable[tuple[Verdict, Sequence[Bar]]], pounds: Rates
) -> defaultdict[date, Decimal]:
    """The lines' trades' pounds by day (`walk`), added up."""
    book = defaultdict[date, Decimal](Decimal)
    for trade in walk(lines, pounds):
        for day, gain in trade:
            book[day] += gain
    return book


def survival(
    lines: Sequence[tuple[Verdict, Sequence[Bar]]],
    pounds: Rates,
    sessions: Sequence[date],
    name: str,
    stressed: tuple[Answer, str],
) -> tuple[Answer, str]:
    """How bad the pool's book could have run: its trades (`walk`), each its first session's index
    on the market's `sessions` and each session's gain as a part of one place, the capital over
    HOLDINGS that the sizer gives a line (`Held`; `_book` cuts it to the account's), handed to
    `book_fall.judge_book` at the desk's HOLDINGS places; the lesser of that and the pool's
    `stressed` answer, both reasons said. A record too short is THIN, never a PASS."""
    made = list(walk(lines, pounds))
    every = [day for trade in made for day, _ in trade]
    if not sessions or not every or max(every) > sessions[-1]:
        return Answer.FAULT, f"the market's {len(sessions)} sessions do not reach every day held"
    #: the book's own record, as `spread` cuts it: from the session before its first day to its last
    window = sessions[
        max(bisect_left(sessions, min(every)) - 1, 0) : bisect_right(sessions, max(every))
    ]
    trades, place = list[book_fall.Held](), CAPITAL / HOLDINGS
    for trade in made:
        gains = defaultdict[int, Decimal](Decimal)
        for day, gain in trade:
            gains[bisect_left(window, day)] += gain
        first, last = min(gains), max(gains)
        trades.append(
            book_fall.Held(first, tuple(float(gains[i] / place) for i in range(first, last + 1)))
        )
    said, why = book_fall.judge_book(trades, len(window), name)
    least = min(stressed[0], said)
    return least, f"stress {stressed[0].name}: {stressed[1]}; resampled {said.name}: {why}"


def spread(against: Against, lines: int) -> tuple[list[Bar], list[float], list[float]]:
    """Each of the basket's `lines` holds CAPITAL over `lines` of the one capital, so a day's pounds
    (`against.book`) are a part of that part. The basket's days and its market's, paired, from the
    bar before the first day to the last day's booked session: the first of the market's venue on
    or after it (`venues.sessions`). No bar for it, or before the first, is a `Hole`; one past the
    market's last, refused. The market's bars from the one before the first day, beside both."""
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
    ours = [float(sold[b.day]) for b in bars[1:]]
    if not against.weathered:
        return bars, ours, market
    kept = {booked(day) for day in against.book}  #: the market over the same held days only
    pick = [i for i, b in enumerate(bars[1:]) if b.day in kept]
    return (
        [bars[0], *(bars[i + 1] for i in pick)],
        [ours[i] for i in pick],
        [market[i] for i in pick],
    )


def days(against: Against, lines: int) -> tuple[list[float], list[float]]:
    """The basket's days and its market's, paired (`spread`)."""
    _, ours, theirs = spread(against, lines)
    return ours, theirs


def held(against: Against, dates: Sequence[date]) -> list[float]:
    """The rule's own lines simply held, equally: each day's mean close-on-close move, in pounds, of
    the lines with a close on it and the day before (a day none has moves nothing)."""
    wanted = set(dates)  #: a rate is asked only for a day compared, never a line's whole past
    marks = [
        {b.day: b.close * rung.rate(line, against.rates, b.day) for b in own if b.day in wanted}
        for line, own in against.lines
    ]
    out = list[float]()
    for was, now in zip(dates, dates[1:], strict=False):
        moved = [float(m[now] / m[was] - 1) for m in marks if was in m and now in m]
        out.append(fmean(moved) if moved else 0.0)
    return out


def beaten(against: Against, lines: int) -> tuple[Answer, str]:
    """The market rung of a basket (as `market.judge` of a line): its excess over the venue's market
    and over its own lines held equally, each in standard errors; PASS needs both (`rung.band`)."""
    if not against.lines:
        return Answer.FAULT, "no lines of the rule to set the basket beside, held equally"
    bars, ours, theirs = spread(against, lines)
    if len(ours) < MIN_TRADES:
        return Answer.THIN, f"{len(ours)} days: under {MIN_TRADES} the market is not beaten"
    lines_held = held(against, [b.day for b in bars])
    try:
        wide, own = fit(ours, theirs), fit(ours, lines_held)
    except ValueError as why:  #: no spread to judge by is a named fault, never a pass
        return Answer.FAULT, str(why)
    return rung.band(min(wide.t, own.t)), (
        f"over {len(ours)} days, {wide.t:.2f} standard errors beyond {wide.beta:.2f} of "
        f"{against.line.symbol}'s moves and {own.t:.2f} beyond {own.beta:.2f} of its own lines "
        f"held equally; {rung.T_PASS} asked of both"
    )


def retailed(against: Against, lines: int) -> tuple[Answer, str]:
    """The retail rung on a basket's days beside its market's (`judge`)."""
    return judge(*days(against, lines))


def grade(
    basket: Verdict,
    against: Against,
    lines: int,
    read: Callable[[Against, int], tuple[Answer, str]] = retailed,
) -> tuple[Answer, str] | None:
    """A rung of a pooled basket beside its market while EASED, `read` the retail (default) or the
    market's (None while not); one the first rung could not judge inherits that answer; a stale
    market or a `Hole` in it is named: FAULT."""
    if not verdict.EASED:
        return None
    if basket.answer in (Answer.FAULT, Answer.THIN):
        return basket.answer, "the first rung found too few trades, or none, to set beside it"
    end = against.bars[-1].day if against.bars else "nowhere, none held"
    sold = max(p.held[1] for p in basket.trades)
    if not against.bars or against.bars[-1].day < sold:  #: stale: the rung's gap, never a crash
        return Answer.FAULT, f"{against.line.symbol}'s bars end {end}, before a sale on {sold}"
    try:
        return read(against, lines)
    except Hole as hole:  #: a named hole leaves the rung FAULT, never the next bar
        return Answer.FAULT, str(hole)


MARKET_RUNG = "market"  #: the basket's rung beside its market and its own lines (`beaten`)
NAME = ("BASKET", "all lines pooled")  #: the line and venue of a basket's cell, its window after
RETAIL = "retail"  #: the basket's own rung beside its market (`grade`, rung 12 of the map)


def weathered(lines: Sequence[Verdict], state: str, labels: Mapping[date, str]) -> list[Verdict]:
    """The lines' first-rung verdicts left with the trades decided on a day labelled `state`
    (`weather.decided`: the label of the last session before the buy, known that evening), every
    other trade dropped; the pool, the days and the five checks read only these (REG-01)."""
    return [
        replace(v, trades=tuple(p for p in v.trades if weather.decided(labels, p.held[0]) == state))
        for v in lines
    ]


def asked() -> tuple[str, ...]:
    """The five checks, the only rungs that hold a pooled rule back (`verdict.FIVE`); every other
    rung is shown as information."""
    return verdict.FIVE


def read_off(lines: Sequence[Verdict]) -> tuple[tuple[str, tuple[Answer, str]], ...]:
    """Each declared rung that reads the priced trades alone (no `redrawn`), read on the lines'
    pooled trades, for the ladder to hand its basket (O215)."""
    pooled = pool(lines)
    declared = rung.found(ladder_parts.RUNGS)[0]
    return tuple((one.name, one.read(pooled)) for one in declared if one.redrawn is None)


@dataclass(frozen=True)
class LadderRungs:
    """The rungs the ladder ran for a rule, shown as information: each its name, answer and
    reason, once."""

    said: tuple[tuple[str, tuple[Answer, str]], ...]

    def __post_init__(self) -> None:
        names = [name for name, _ in self.said]
        if len(set(names)) != len(names):
            raise ValueError(f"the ladder may hand a basket each rung once: {names}")


def pool(lines: Sequence[Verdict]) -> Verdict:
    """The lines' first-rung verdicts as one: every priced trade, the window earliest to latest."""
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


def folded(against: Against, lines: Sequence[Verdict]) -> tuple[Answer, str]:
    """The folds rung of a basket, read from the one book's marked days (`spread`), as the retail
    rung and the luck are: the worst of the last five whole years; a FAULT with its reason where
    the days cannot be marked or the years are not there."""
    window = (min(v.key.cell.start for v in lines), max(v.key.cell.end for v in lines))
    try:
        bars, ours, _ = spread(against, len(lines))
        days = [(b.day, Decimal(g)) for b, g in zip(bars[1:], ours, strict=True)]
        bought = [p.trade.bought for v in lines for p in v.trades]
        pooled = folds.pool_days(days, bought, len(lines), window)
    except ValueError as why:
        return Answer.FAULT, f"the folds could not be run: {why}"
    return pooled.answer, pooled.reason


def _marked_days(
    against: Against | None, lines: int, looks: int
) -> tuple[tuple[Answer, str], tuple[Answer, str]]:
    """The luck and the years answers on the book's marked days, `looks` the rules tried; a FAULT
    with its reason where the days cannot be marked (no market, a stale one, a named `Hole`)."""
    try:
        if against is None:
            raise ValueError("no marked days: no market was handed")
        bars, ours, _ = spread(against, lines)
    except ValueError as why:
        return (Answer.FAULT, str(why)), (Answer.FAULT, str(why))
    gains = list(zip((b.day for b in bars[1:]), ours, strict=True))
    luck = f"{len(gains)} marked days, {verdict.luck_bar(looks):.2f} standard errors asked of the "
    years = f"the last {verdict.YEARS_READ} whole years together above nothing, none "
    return (
        (verdict.luck_answer(gains, looks), luck + f"{looks} rules tried"),
        (verdict.years_answer(gains), years + f"{verdict.YEAR_T} standard errors below"),
    )


def row(
    tag: int | str,
    rule: str,
    lines: Sequence[Verdict],
    looks: int,
    stressed: Answer,
    against: Against | None,
    ran: LadderRungs,
    survived: tuple[Answer, str] | None = None,
) -> dict[str, Any]:
    """The basket's line of the results file: its answer, the rungs read from its pooled trades
    and its reasons, charged `looks` trials, the set's baskets. `stressed` is the least of its
    lines' stress answers; `against` its market (while EASED, the retail rung); `ran` the rungs
    the ladder ran for it; `survived` its survival, read by `survival` and by nothing else (a
    FAULT where none was handed, refused where it is better than the stress). Only the five checks
    answer (`verdict.five_checks`), the rest shown; too few trades, a fault and the yearly stop
    are said as they are."""
    basket = pool(lines)
    (one,) = deflated.judge([basket], looks - 1)  #: every other basket of the set
    rungs = dict(ran.said) | verdict.named(basket, one)  #: shown; the basket's own reads win
    rungs.pop(RETAIL, None)  #: read below from its own days, never handed in its place
    rungs.pop(MARKET_RUNG, None)
    for name, read in ((RETAIL, retailed), (MARKET_RUNG, beaten)):
        if against is not None and (said := grade(basket, against, len(lines), read)) is not None:
            rungs[name] = said
    rungs["survival"] = survived or (Answer.FAULT, "no survival was handed")
    if rungs.get("stress", (stressed, ""))[0] is not stressed or rungs["survival"][0] > stressed:
        handed = rungs.get("stress"), rungs["survival"]
        raise ValueError(f"a basket stands on {stressed} stress, handed {handed}")
    rungs["costs"] = rung_costs.RUNG.read(basket)
    rungs["market"] = rungs.get(MARKET_RUNG, (Answer.FAULT, "no market was handed"))
    rungs["luck"], rungs["years"] = _marked_days(against, len(lines), looks)
    five = {name: rungs[name][0] for name in asked()}
    if basket.answer in (Answer.FAULT, Answer.THIN):  #: too few trades, or a fault: said as it is
        answer = basket.answer.name
    elif one.yearly is not None and one.yearly > verdict.SHARPE_STOP:
        answer = "STOP"
    else:
        answer = verdict.five_checks(five, one.yearly or 0.0)
    return {
        "set": tag,
        "cell": [rule, *NAME, *batch.row(basket.key.cell)[3:]],  #: a cell's shape, its window
        "trials": looks,
        "trades": len(basket.trades),
        "rungs": verdict.reported(rungs),
        "unrun": {},
        "every": answer == Answer.PASS.name,
        "answer": answer,
    }
