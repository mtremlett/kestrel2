"""rung_ci - THE LADDER'S THIRD RUNG: is the mean gain of a rule's trades, after costs, clear
of nothing by its whole confidence interval? The ladder reads it beyond the bills (`cleared`,
R-MONEY-65): each trade's gain less what cash in bills earned over its days held.

The interval is the mean plus and minus T_PASS standard errors (Wasserman, All of Statistics,
6.3.2), the sample's own deviation estimating the spread. The rung answers on the whole interval,
not on a sign: wholly above nothing PASS, wholly below FAIL, holding nothing DOUBT. Under MIN_TRADES
trades it is THIN, never a fail; no gain at all is a FAULT in the test (LAD-06, LAD-09); gains
with no spread are refused loudly. Its two errors and thirty trades are the first rung's own
(`lab/rung.py`), read from there. It does not call `rung.band`: the interval is open at both
ends (strictly above or below nothing), `band` is closed at T_PASS, so folding would move a
boundary case.

THE BLOCK BOOTSTRAP (rung 11, R-RUNNER-121), folded in here (decision e): does the rule still
earn when its days are drawn again in blocks?


The first rung's standard errors take each trade for a draw of its own. A rule's days are not:
the good and the bad come in runs. This rung keeps the runs. The rule's days (each day's gain
after every cost, as a part of the pounds its trade took: `market.daily`), from its first
judged trade's buy to its last one's sale, are taken in blocks of BLOCK days in a row, a block
that runs off the end going on from the start, and DRAWS histories are made of whole blocks
drawn with replacement, as many as cover the days. THE SHARE is the part of those histories
that made nothing or lost, and the rung PASSES a share of at most RATE. It gates. The Monte
Carlo rung (`lab/montecarlo.py`) draws single trades and only measures; blocks of one day
would be that rung again.

ITS STATED RATE is RATE: of rules with no edge, about that part pass, WHILE THEIR RUNS ARE
SHORTER THAN A BLOCK. Measured over 3,000 edgeless cells of 1,500 days: 0.024 of plain noise
passed, 0.03 of noise in runs of five days, 0.06 in runs of twenty, 0.15 in runs of sixty. A
rule whose luck lasts for months is the folds' and the regimes' to catch, not this rung's.

IT READS THE FIRST RUNG'S VERDICT, as every declared rung does (`rung.Rung`): the trades a
tape holds, priced once, beside the bars that made them; it prices and simulates nothing.
KEYED (`bootstrap_key`) by what keys the tape (the rule's code, the engine's, the bars, the
window), by this module's code and all it reaches (the cost model with it), by the capital the
trades were sized at, by the numpy that draws, and by each day's rate for a line not in pounds.

FAILING FAIRLY (LAD-06). Where the first rung found too few trades, or none, the answer is the
first rung's and nothing is drawn; days too few to fill BLOCKS blocks are THIN, never a fail.
The draw is seeded by the cell's name, so a cell judged again is drawn the same. `RUNG.judge` and
`RUNG.cleared` are where it is called (decision e): a PASS of the interval stands only if the
redrawn blocks pass too, else it is DOUBT, the interval holding nothing once the days' runs are
kept.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, localcontext

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from desk.command import CAPITAL
from desk.store import Bar
from desk.strategy import ARITHMETIC
from lab import cell, market, rung, tape
from lab.cell import Record
from lab.rung import MIN_TRADES, T_PASS, Answer, Rates, Rung


def judge(gains: Sequence[Decimal]) -> Answer:
    """The rung's answer on the gains of the judged trades."""
    if not gains:
        return Answer.FAULT
    if len(gains) < MIN_TRADES:
        return Answer.THIN
    _, low, high = rung.interval(gains)
    if low > 0:
        return Answer.PASS
    return Answer.FAIL if high < 0 else Answer.DOUBT


def _judged(first: rung.Verdict) -> tuple[Answer, str]:
    """The interval rung as the ladder reads it: its answer, and the interval in words. Too few
    trades is the first rung's own answer (`rung.decide`, on trades): the loss planted at a stop
    (G2) is among the gains the interval reads, never a trade counted."""
    if first.answer in (Answer.FAULT, Answer.THIN):
        many = len(first.trades)
        return first.answer, f"{many} trades: under {MIN_TRADES} the interval is not read"
    answer = judge(first.gains)
    _, low, high = rung.interval(first.gains)
    return answer, f"the mean gain lies in {low:.4f} to {high:.4f} after costs; needs above nothing"


BILLS_YEAR = 365  #: a day earns a 365th of the bills' yearly rate, as `book.interest` pays cash


def bills(held: tuple[date, date], months: Rates) -> Decimal:
    """What a pound in bills earns over a trade's days held, its buy's fill to its sale's: each
    calendar day its month's rate (the bills line's bar on the month's first day, percent a year)
    over 100 and BILLS_YEAR. A month the line lacks is refused by name, never taken as nothing."""
    days = Counter((held[0] + timedelta(n)).replace(day=1) for n in range((held[1] - held[0]).days))
    if lacked := sorted(set(days) - set(months)):
        raise ValueError(f"the bills line holds no rate for {lacked[0]:%B %Y}")
    with localcontext(ARITHMETIC):
        return sum((months[month] * n for month, n in days.items()), Decimal(0)) / 100 / BILLS_YEAR


def cleared(first: rung.Verdict, months: Rates) -> tuple[Answer, str]:
    """THE CASH HURDLE (R-MONEY-65): the interval read on what each trade made BEYOND the bills
    over its own days held, so a rule earning less than cash is never PASS. The one loss planted
    (G2) is the lowest of the stops' losses, each beyond the bills over its own trade's days."""
    if first.answer in (Answer.FAULT, Answer.THIN):
        return _judged(first)
    beyond = [p.gain - bills(p.held, months) for p in first.trades]
    stops = [p.stopped - bills(p.held, months) for p in first.trades if p.stopped is not None]
    gains = (*beyond, min(stops)) if stops else tuple(beyond)
    _, low, high = rung.interval(gains)
    words = f"the mean gain beyond the bills lies in {low:.4f} to {high:.4f} after costs"
    return judge(gains), f"{words}; needs above nothing"


BLOCK = 20  #: days in a row to a block: a month of sessions, longer than most trades are held
BLOCKS = 30  #: the fewest blocks of days to draw from, as the first rung asks thirty trades
DRAWS = 5_000
RATE = 0.025  #: the stated rate, one in forty: 1.96 standard errors on one side


@dataclass(frozen=True)
class Redrawn:
    """The rung's answer on one cell, with the share it was given on."""

    days: int  #: the rule's days, first buy to last sale; none where the first rung answered
    share: float | None  #: the part of the redrawn histories that made nothing or lost
    answer: Answer  #: PASS or FAIL; THIN or FAULT where there was too little to draw


def share(returns: Sequence[float], seed: int) -> float:
    """The part of DRAWS histories, each of whole blocks of BLOCK of the days in a row drawn
    with replacement, that made nothing or lost."""
    days = np.asarray(returns, dtype=float)
    wrapped = np.take(days, np.arange(len(days) + BLOCK - 1), mode="wrap")
    sums = sliding_window_view(wrapped, BLOCK).sum(axis=1)  #: each block's gain, by its first day
    drawn = np.random.default_rng(seed).integers(0, len(days), (DRAWS, -(-len(days) // BLOCK)))
    return float((sums[drawn].sum(axis=1) <= 0).mean())


def redrawn(returns: Sequence[float], seed: int) -> Redrawn:
    """THE RUNG'S ONE DECISION, on a rule's days in their order: THIN under BLOCKS blocks of
    them, else PASS on a share of at most RATE and FAIL on more."""
    if len(returns) < BLOCKS * BLOCK:
        return Redrawn(len(returns), None, Answer.THIN)
    part = share(returns, seed)
    return Redrawn(len(returns), part, Answer.PASS if part <= RATE else Answer.FAIL)


def bootstrap(first: rung.Verdict, bars: Sequence[Bar], rates: Rates) -> Redrawn:
    """The first rung's priced trades, as every declared rung reads them, their days drawn
    again in blocks."""
    if first.answer in (Answer.FAULT, Answer.THIN):
        return Redrawn(0, None, first.answer)
    c = first.key.cell
    if cell.key(c, bars).data != first.key.data:
        raise ValueError(f"{c}: these bars did not make the first rung's verdict")
    made = market.daily(first.trades, cell.shown(c, bars), c.line, rates)
    begun, ended = min(made), max(made)  #: its first judged buy's fill, and its last sale's
    days = [float(made.get(bar.day, 0)) for bar in bars if begun <= bar.day <= ended]
    return redrawn(days, int(hashlib.sha256(str(c).encode()).hexdigest()[:16], 16))


def bootstrap_key(record: Record, rates: Rates) -> str:
    """What made the answer: the parts of the tape's key, this module's code with them, the
    numpy whose draws they are, and the rates a line not in pounds is priced at."""
    made, c = record.key, record.key.cell
    days = sorted(day for day in rates if day <= c.end and c.line.currency != "GBP")
    parts = [
        tape.rule_code(c.strategy),
        made.rung(__name__).code,
        made.data,
        str(c),
        np.__version__,
    ]
    parts += [f"capital {CAPITAL}"]  #: the first rung sized every trade at it
    parts += [f"{day} {rates[day]}" for day in days]
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


def _drawn(first: rung.Verdict, bars: Sequence[Bar], rates: Rates) -> tuple[Answer, str]:
    """The interval rung's answer on nothing, held to the block bootstrap's (`_held`)."""
    return _held(_judged(first), first, bars, rates)


def _cash(
    first: rung.Verdict, bars: Sequence[Bar], rates: Rates, months: Rates
) -> tuple[Answer, str]:
    """RUNG 3 AS THE LADDER READS IT (R-RUNGS-67): the interval beyond the bills (`cleared`), held
    to the block bootstrap's (`_held`), so a rule earning less than cash is never PASS."""
    return _held(cleared(first, months), first, bars, rates)


def _held(
    said: tuple[Answer, str], first: rung.Verdict, bars: Sequence[Bar], rates: Rates
) -> tuple[Answer, str]:
    """An interval's PASS held to the block bootstrap's: a share of redrawn histories above RATE
    that made nothing turns it to DOUBT."""
    answer, words = said
    if answer is not Answer.PASS:
        return answer, words
    drawn = bootstrap(first, bars, rates)
    if drawn.answer is Answer.THIN:  #: too few days to draw, never a fail (LAD-06), and said
        return answer, f"{words}; block redraw skipped: {drawn.days} days, under {BLOCKS * BLOCK}"
    if drawn.answer is not Answer.FAIL:
        return answer, words
    return Answer.DOUBT, f"{words}; but {drawn.share:.3f} of redrawn runs of days made nothing"


RUNG = Rung(
    "ci", f"the mean gain is clear of the bills by {T_PASS} standard errors", _judged, _drawn, _cash
)
