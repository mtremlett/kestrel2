"""rung - THE LADDER'S FIRST RUNG: does a strategy earn on a line after the broker's costs, by
more than chance would give?

A cell's trades (`lab/cell.py`) are priced as the desk trades: decided after a close, filled at the
next open, sized by the desk's sizer from the one capital number, the line alone in the book.
A trade is judged once its buy fills on a bar the rule was shown. MARKED OPEN (his 29 Nov): one
still held at the window's end, or sold on its last bar, is sold at that last close with a sale's
every cost, unless its stop sold it first; the verdict counts them. ONE HOLDING MODEL
(`lab.spec.Holding`): an OVERNIGHT trade is sized and bought at the close it was decided on and
sold at the next bar's open (Friday's close to Monday's open is one trade), the rule's own sell
unread; no stop rests while the market is shut, so an open at or under its level is the stop's
sale at that open. A SAME_DAY trade is sized on the close it was decided on, bought at the next
open and sold at that day's close, the rule's own sell unread; its stop rests from the buy, so a
low at or under its level is the stop's sale there, or at the open when the day opened under it.
A NEXT_OPEN row naming a resting stop (`lab.block_resting`) rests its own level each day, or the
desk's where that is the tighter, and buys nothing that opens at or under its own.

ITS COSTS WHOLE, by the desk's one cost model (`orders.charges`), none worked out here: commission,
a sale's fees, half the spread and slippage on both legs (a stop's sale slips further), the
conversion on a line not in pounds and the UK tax on a purchase. Each fill is in pounds at its own
day's rate, the order sized at the morning's, so a dollar line carries the currency's gain or
loss; a pound line reads no rate. A day whose rate is needed and is missing or not above nothing
is refused loudly. A sale whose morning opens at or under the resting stop is the stop's sale.

The rung passes a strategy when it made at least MIN_TRADES judged trades and the mean of
their returns after costs is at least T_PASS standard errors above nothing. Every verdict
names the broker whose schedule priced it.

FAILING FAIRLY (LAD-06, STR-12). A strategy is failed only by a test that could have passed
it. Under MIN_TRADES judged trades the answer is THIN, never a fail, and so is no judged trade
on the line (his ruling, 11 Dec: "Yes, unless never trades"); a rule that trades on no line of
its set is the folds rung's FAULT (`lab/folds.py`), the sizing's refusal this rung's. `judge`
gives no verdict on code that is not the published rule (`lab/published.py`); gains with no
spread at all are refused loudly.
THE AUTHOR'S RESULT FIRST. A rule with an author's figure on file (`lab/reproduce.py`) is given
no verdict until each figure's reproduction is handed over, made by the code as it now is; the
verdict carries them. The trades counted are the effective ones: each judged whole, each its own
bet, since a rule holds one position on a line at a time.
ITS STATED RATE: a cell with no edge passes at most as often as Student's t on MIN_TRADES trades
reaches T_PASS (`luck.tail`, about 2.7%); `noise_band` is the exact binomial count of passes that
so many noise cells, of this rung or any other, land in all but once in a thousand runs.
"""

from __future__ import annotations

import enum
import hashlib
import importlib
import inspect
import pkgutil
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, localcontext
from functools import partial
from math import comb
from types import ModuleType
from typing import TYPE_CHECKING

from desk import orders
from desk.broker import Pretend
from desk.lines import Line
from desk.orders import Charges, Leg, Settings
from desk.orders import Refused as Declined
from desk.store import NO_RATES as NO_RATES  #: a pound line's, which reads no rate
from desk.store import Bar
from desk.strategy import ARITHMETIC, Action, Decision
from lab import cell, published, rulebook
from lab.block_resting import RESTING_STOPS, Resting
from lab.cell import Cell, Key, Record, Trade
from lab.spec import Holding

if TYPE_CHECKING:  # lab.reproduce reads lab.market, which imports this module: types only
    from lab.reproduce import Reproduction

#: A-GATE (AG-01): thirty trades is the fewest a t-statistic can fairly judge; two errors the bar.
MIN_TRADES = 30
T_PASS = Decimal(2)
#: A noise band holds all but this share of runs of a sound rung, split between its two ends.
MISS = 0.001
#: Pounds per unit of a line's currency, for each day it trades.
Rates = Mapping[date, Decimal]


class Answer(enum.IntEnum):
    """A rung's answer. Read together (folds, rungs), the least is given: fault, fail, thin."""

    FAULT = 0  #: the test is at fault (a refusal, no trade on any line): nothing of the rule
    FAIL = 1  #: enough trades, and it did not earn
    THIN = 2  #: not enough evidence: too few trades to pass it, or to fail it
    DOUBT = 3  #: neither a win nor a loss: not promoted, and not thrown away
    PASS = 4


@dataclass(frozen=True)
class Priced:
    trade: Trade
    shares: int
    paid: Decimal  #: pounds the shares' value took at the buy's fill, at that day's rate
    received: Decimal  #: pounds their value brought at the sale's fill, at its own day's rate
    costs: Charges  #: every cost of both legs, line by line, from the desk's one cost model
    held: tuple[date, date]  #: the day its buy filled, and the day its sale did
    #: the return had its stop sold it, with a stop's costs (G2); None for a hand-built trade
    stopped: Decimal | None
    marked: bool = False  #: still held at the window's end: sold at its last close

    @property
    def gross(self) -> Decimal:
        """Pounds the two prices and the two rates made, before any cost."""
        return self.received - self.paid

    @property
    def gain(self) -> Decimal:
        """The return after every cost, on the pounds the shares' value took."""
        return (self.gross - self.costs.total) / self.paid


@dataclass(frozen=True)
class Verdict:
    key: Key
    broker: str  #: whose schedule priced it
    trades: tuple[Priced, ...]
    t: Decimal | None  #: the mean gain in standard errors; None under two trades
    answer: Answer  #: PASS, FAIL, THIN or FAULT: the first rung never answers DOUBT
    reproduced: tuple[Reproduction, ...]  #: the published results behind it, if on file
    #: REFUSED: the desk's sizing declined a trade of the record (one share costs more than the
    #: room); the words of its refusal. A judged outcome with no trades, never an error or a pass.
    refusal: str | None = None

    @property
    def refused(self) -> bool:
        """The desk's sizing declined the line at this capital: nothing was priced."""
        return self.refusal is not None

    @property
    def marked(self) -> int:
        """How many of its trades were still held at the window's end, priced at its last close."""
        return sum(p.marked for p in self.trades)

    @property
    def gains(self) -> tuple[Decimal, ...]:
        """For the standard errors: each judged gain and ONE MORE planted at a stop (G2)."""
        return planted(self.trades)

    @property
    def passed(self) -> bool:
        return self.answer is Answer.PASS


def judge(
    record: Record,
    bars: Sequence[Bar],
    settings: Settings,
    rates: Rates,
    reproduced: Sequence[Reproduction] = (),
) -> Verdict:
    """The record's trades priced on the bars that made it, as its rule's own spec holds them
    (a rule with no spec row: next open); none before its reproductions."""
    return judged(record, _read(record, bars), settings, rates, reproduced)


def judged(
    record: Record,
    read: Sequence[Bar],
    settings: Settings,
    rates: Rates,
    reproduced: Sequence[Reproduction] = (),
) -> Verdict:
    """`judge` on the bars the rule was shown, which the caller made the record from: a
    shuffle's history, run or read back by its tape (`lab/tape.py`), is never hashed again."""
    from lab import reproduce  # it reads lab.market, which imports this module: read when asked

    published.proven(record.key.cell.strategy)
    behind = reproduce.settled(record.key.cell.strategy, reproduced)  #: before anything is priced
    try:
        done = _trades_priced(record, read, settings, rates)
    except Declined as error:  #: the one place the sizing's refusal is judged: as REFUSED
        return Verdict(
            record.key.rung(__name__), orders.BROKER, (), None, Answer.FAULT, behind, str(error)
        )
    return verdict(record.key, done, reproduced)


def priced(
    record: Record, bars: Sequence[Bar], settings: Settings, rates: Rates
) -> tuple[Priced, ...]:
    """The record's trades whose buy filled, priced on the bars that made it as its rule's own
    spec holds them (a rule with no spec row: next open); the sizing's refusal raised. Its rule's
    publication is not asked: `judge` asks it, and only a study that gives no verdict reads
    this."""
    return _trades_priced(record, _read(record, bars), settings, rates)


def _read(record: Record, bars: Sequence[Bar]) -> tuple[Bar, ...]:
    """The bars the record's rule was shown, refused unless they and this code made it."""
    if cell.key(record.key.cell, bars) != record.key:
        raise ValueError(f"{record.key.cell}: these bars or this code did not make the record")
    return cell.shown(record.key.cell, bars)


def _trades_priced(
    record: Record, read: Sequence[Bar], settings: Settings, rates: Rates
) -> tuple[Priced, ...]:
    """`priced` on the bars the rule was shown."""
    at = {bar.day: n for n, bar in enumerate(read)}
    spec = rulebook.specs().get(record.key.cell.strategy.partition("[")[0])
    price = _PRICE[Holding.NEXT_OPEN if spec is None else spec.holding]
    if spec is not None and spec.underlying not in (None, record.key.cell.line.underlying):
        return ()  #: a row for one underlying buys no other's line, whatever its ticker
    done = [t for t in record.trades if at[t.bought] + 1 < len(read)]  #: its buy filled
    with localcontext(ARITHMETIC):
        if spec is not None and spec.stop in RESTING_STOPS and price is _price:
            levels = _levels(record.key.cell.strategy, read)
            price = partial(_rested, levels=levels)
            done = [t for t in done if read[at[t.bought] + 1].open > levels[t.bought]]
        return tuple(price(record.key.cell, t, read, at, settings, rates) for t in done)


def planted(priced: Sequence[Priced]) -> tuple[Decimal, ...]:
    """The gains of the judged trades and the one more that is planted among them (G2)."""
    gains = tuple(p.gain for p in priced)
    stops = [p.stopped for p in priced if p.stopped is not None]
    return (*gains, min(stops)) if stops else gains


def verdict(
    key: Key, priced: tuple[Priced, ...], reproduced: Sequence[Reproduction] = ()
) -> Verdict:
    """The first rung's one rule, on trades already priced, once the rule's author's own
    result is reproduced."""
    from lab import reproduce  # it reads lab.market, which imports this module: read when asked

    behind = reproduce.settled(key.cell.strategy, reproduced)
    with localcontext(ARITHMETIC):
        t = standard_errors(planted(priced)) if len(priced) > 1 else None
    return Verdict(key.rung(__name__), orders.BROKER, priced, t, decide(len(priced), t), behind)


def decide(trades: int, t: Decimal | None) -> Answer:
    """The first rung's one rule, wherever gains are judged: THIN under MIN_TRADES, none among
    them (his 11 Dec), then PASS or FAIL."""
    if t is None or trades < MIN_TRADES:
        return Answer.THIN
    return Answer.PASS if t >= T_PASS else Answer.FAIL


def band(t: Decimal | float) -> Answer:
    """The three-band rule of t, wherever a judged t has a missing middle: PASS at T_PASS standard
    errors above nothing, FAIL at that far below, DOUBT between (LAD-08)."""
    if t >= T_PASS:
        return Answer.PASS
    return Answer.FAIL if t <= -T_PASS else Answer.DOUBT


def standing(answer: Answer, t: Decimal | None) -> tuple[Answer, bool, Decimal | int]:
    """The sort key of "worst fold", wherever folds are judged: the worst answer, then the lowest
    t, a missing t lowest of all; `min` over it gives the fold judged on, the older of equals."""
    return answer, t is not None, t or 0


def _price(
    c: Cell,
    trade: Trade,
    read: Sequence[Bar],
    at: Mapping[date, int],
    settings: Settings,
    rates: Rates,
) -> Priced:
    """Sized at the close it was decided on, bought at the next open through the desk's own
    pretend broker, where its stop rests; sold by the stop, or at the open after the sell, or,
    still held at the window's end, at its last close. Each leg's value and its every cost in
    pounds at its own day's rate."""
    line, decided = c.line, at[trade.bought]
    out = len(read) if trade.sold is None else at[trade.sold] + 1
    decision = Decision(c.strategy, c.line.symbol, trade.bought, Action.BUY)
    held = read[decided + 1 : out]
    sized_at = rate(line, rates, held[0].day)
    order = orders.size(decision, line, read[decided].close, sized_at, settings, {})
    broker = Pretend({line: held}, {})
    broker.open(held[0].day)
    broker.place(order)
    for bar in held[1:]:
        broker.open(bar.day)
    (bought, *stopped) = broker.fills()
    if stopped:
        sale = (Leg.STOP, stopped[0].price, stopped[0].day)
    elif out == len(read):  #: marked open: sold at the window's last close
        sale = (Leg.SALE, read[-1].close, read[-1].day)
    else:  #: an open at or under the stop is the stop's sale: it rests there before the sale
        sale = _at_open(read[out], order.stop)
    buy, marked = (Leg.BUY, bought.price, bought.day), out == len(read) and not stopped
    return _priced(line, rates, order, trade, buy, sale, marked)


def _levels(strategy: str, read: Sequence[Bar]) -> dict[date, Decimal]:
    """The level a row's resting stop stands at after each close, in the market or for a buy decided
    there, by the rule run again on the bars its record was made from."""
    rule, holding, levels = rulebook.rule(strategy)(), False, dict[date, Decimal]()
    stop = vars(rule)["_stop"]
    if not isinstance(stop, Resting):
        raise TypeError(f"{strategy}: its stop {stop!r} rests at no level")
    for bar in read:
        holding = rule.step(bar, holding)
        if stop.level is not None:
            levels[bar.day] = stop.level
    return levels


def _rested(
    c: Cell,
    trade: Trade,
    read: Sequence[Bar],
    at: Mapping[date, int],
    settings: Settings,
    rates: Rates,
    levels: Mapping[date, Decimal],
) -> Priced:
    """`_price` for a row whose own stop rests at the broker: each day from the buy's the level of
    the close before it, or the desk's where higher, sells at the worse of it and the open."""
    line, decided = c.line, at[trade.bought]
    out = len(read) if trade.sold is None else at[trade.sold] + 1
    first = read[decided + 1]
    decision = Decision(c.strategy, line.symbol, trade.bought, Action.BUY)
    own = level if (level := levels[trade.bought]) > 0 else None
    sized_at = rate(line, rates, first.day)
    order = orders.size(decision, line, read[decided].close, sized_at, settings, {}, level=own)
    buy = (Leg.BUY, first.open, first.day)
    for n in range(decided + 1, out):
        bar, rests = read[n], max(order.stop, levels[read[n - 1].day])
        if bar.low <= rests:
            sale = (Leg.STOP, min(bar.open, rests), bar.day)
            return _priced(line, rates, order, trade, buy, sale)
    if out == len(read):  #: marked open: sold at the window's last close
        return _priced(line, rates, order, trade, buy, (Leg.SALE, bar.close, bar.day), True)
    sale = _at_open(read[out], max(order.stop, levels[bar.day]))
    return _priced(line, rates, order, trade, buy, sale)


def _overnight(
    c: Cell,
    trade: Trade,
    read: Sequence[Bar],
    at: Mapping[date, int],
    settings: Settings,
    rates: Rates,
) -> Priced:
    """Sized and bought at the close it was decided on, sold at the next bar's open; no stop
    rests overnight, so an open at or under its level is the stop's sale at that open."""
    line, close, morning = c.line, read[at[trade.bought]], read[at[trade.bought] + 1]
    decision = Decision(c.strategy, line.symbol, trade.bought, Action.BUY)
    order = orders.size(decision, line, close.close, rate(line, rates, close.day), settings, {})
    buy = (Leg.BUY, close.close, close.day)
    spec = rulebook.specs().get(c.strategy.partition("[")[0])
    quoted = spec is not None and spec.underlying is not None  #: one underlying: its quoted spread
    return _priced(line, rates, order, trade, buy, _at_open(morning, order.stop), quoted=quoted)


def _same_day(
    c: Cell,
    trade: Trade,
    read: Sequence[Bar],
    at: Mapping[date, int],
    settings: Settings,
    rates: Rates,
) -> Priced:
    """Sized at the close it was decided on, bought at the next open and sold at that day's
    close, unless the stop resting from the buy sold it first, as the desk's broker sells it."""
    line, close, day = c.line, read[at[trade.bought]], read[at[trade.bought] + 1]
    decision = Decision(c.strategy, line.symbol, trade.bought, Action.BUY)
    order = orders.size(decision, line, close.close, rate(line, rates, day.day), settings, {})
    stop = (Leg.STOP, min(day.open, order.stop), day.day)
    sale = stop if day.low <= order.stop else (Leg.SALE, day.close, day.day)
    return _priced(line, rates, order, trade, (Leg.BUY, day.open, day.day), sale)


_PRICE = {Holding.NEXT_OPEN: _price, Holding.OVERNIGHT: _overnight, Holding.SAME_DAY: _same_day}
Fill = tuple[Leg, Decimal, date]  #: a leg, its price and its day


def _at_open(bar: Bar, stop: Decimal) -> Fill:
    """A sale at the bar's open: the stop's, when it opens at or under the stop's level."""
    return (Leg.STOP if bar.open <= stop else Leg.SALE, bar.open, bar.day)


def _priced(
    line: Line,
    rates: Rates,
    order: orders.Order,
    trade: Trade,
    buy: Fill,
    sale: Fill,
    marked: bool = False,
    quoted: bool = False,
) -> Priced:
    """Both legs' values and every cost in pounds at each one's day's rate, and the return had
    the stop sold it on the sale's day (G2); `quoted` charges the line's quoted spread."""
    paid, buying = leg(line, rates, order.quantity, *buy, quoted=quoted)
    received, selling = leg(line, rates, order.quantity, *sale, quoted=quoted)
    at_stop, stopping = leg(line, rates, order.quantity, Leg.STOP, order.stop, sale[2], quoted)
    ifstopped = (at_stop - paid - (buying + stopping).total) / paid
    held = (buy[2], sale[2])
    return Priced(trade, order.quantity, paid, received, buying + selling, held, ifstopped, marked)


def leg(
    line: Line,
    rates: Rates,
    shares: int,
    leg: Leg,
    price: Decimal,
    day: date,
    quoted: bool = False,
) -> tuple[Decimal, Charges]:
    """A leg's value and its every cost, in pounds at its own day's rate; `quoted` charges the
    line's quoted spread, a line with none refused by name (`orders.charges`)."""
    at = rate(line, rates, day)
    return shares * price * at, orders.charges(line, leg, shares, price, at, quoted=quoted)


def rate(line: Line, rates: Rates, day: date) -> Decimal:
    """Pounds per unit of the line's currency on the day; a pound line reads no rate."""
    if line.currency == "GBP":
        return Decimal(1)
    given = rates.get(day)
    if given is None or not (given.is_finite() and given > 0):
        raise ValueError(
            f"{line.symbol}: no rate of pounds per {line.currency} to price {day} by: {given}"
        )
    return given


def mean_and_error(gains: Sequence[Decimal]) -> tuple[Decimal, Decimal] | None:
    """The mean and its standard error (sample deviation); None under two gains."""
    if (n := len(gains)) < 2:
        return None
    mean = sum(gains, Decimal(0)) / n
    spread = sum(((g - mean) ** 2 for g in gains), Decimal(0)) / (n - 1)
    if not spread:
        raise ValueError(f"{n} gains all of {mean}: no spread to judge them by")
    return mean, (spread / n).sqrt()


def standard_errors(gains: Sequence[Decimal]) -> Decimal | None:
    """The mean in standard errors; None under two gains."""
    return None if (found := mean_and_error(gains)) is None else found[0] / found[1]


def interval(gains: Sequence[Decimal]) -> tuple[Decimal, Decimal, Decimal]:
    """The mean and its interval, T_PASS standard errors either side; at least two gains, with a
    spread."""
    with localcontext(ARITHMETIC):
        if (found := mean_and_error(gains)) is None:
            raise ValueError(f"{len(gains)} gains: an interval needs two")
        mean, error = found
        return mean, mean - T_PASS * error, mean + T_PASS * error


def noise_band(cells: int, rate: float, miss: float = MISS) -> tuple[int, int]:
    """The fewest and most passes among this many independent cells that each pass at `rate`,
    leaving no more than half of `miss` beyond either end (the exact binomial)."""
    if cells < 1 or not 0 < rate < 1 or not 0 < miss < 1:
        raise ValueError(f"a band of {cells} cells at {rate}, missing {miss}: out of range")
    below = 0.0
    low = high = cells
    for k in range(cells + 1):
        below += comb(cells, k) * rate**k * (1 - rate) ** (cells - k)
        if below > miss / 2 and low == cells:
            low = k
        if below >= 1 - miss / 2:
            high = k
            break
    return low, high


@dataclass(frozen=True)
class Rung:
    """A rung as its module declares it, in `RUNG`: its name, its bar in words, and its one
    judging function, which reads the first rung's verdict (the priced trades) and answers. A
    rung that also needs the bars and the day's rates (the block bootstrap) gives `redrawn`; one
    that a rule must clear beyond cash (rung 3, R-MONEY-65) gives `cash`, read with the bills
    line's months too."""

    name: str
    bar: str
    read: Callable[[Verdict], tuple[Answer, str]]
    redrawn: Callable[[Verdict, Sequence[Bar], Rates], tuple[Answer, str]] | None = None
    cash: Callable[[Verdict, Sequence[Bar], Rates, Rates], tuple[Answer, str]] | None = None

    def judge(
        self, first: Verdict, bars: Sequence[Bar] = (), rates: Rates = NO_RATES
    ) -> tuple[Answer, str]:
        """The rung's answer on the first rung's verdict, the bars that made it and the rates."""
        return self.redrawn(first, bars, rates) if self.redrawn else self.read(first)

    def cleared(
        self, first: Verdict, bars: Sequence[Bar], rates: Rates, months: Rates
    ) -> tuple[Answer, str]:
        """The rung as the ladder reads a cell: `judge`, or `cash` on the bills line's `months`
        (each month's first day, its rate in percent a year), a month it lacks refused by name."""
        return (
            self.cash(first, bars, rates, months) if self.cash else self.judge(first, bars, rates)
        )

    @property
    def code(self) -> str:
        """sha256 of the declaring module's text: part of a cell's key, so a changed rung is
        judged again."""
        text = inspect.getsource(sys.modules[self.read.__module__])
        return hashlib.sha256(text.encode()).hexdigest()


def found(package: str = "lab") -> tuple[tuple[Rung, ...], tuple[str, ...]]:
    """The rungs the package's `rung_*` modules declare, by name order, and the names of those
    that declare none (still wired by hand). A new rung needs no edit of the ladder."""
    root = importlib.import_module(package)
    modules: list[ModuleType] = [
        importlib.import_module(f"{package}.{m.name}")
        for m in sorted(pkgutil.iter_modules(root.__path__), key=lambda m: m.name)
        if m.name.startswith("rung_")
    ]
    declared = [(m, getattr(m, "RUNG", None)) for m in modules]
    for m, one in declared:
        if one is not None and not isinstance(one, Rung):
            raise TypeError(f"{m.__name__}.RUNG is not a rung.Rung: {one!r}")
    rungs = tuple(one for _, one in declared if one is not None)
    names = [one.name for one in rungs]
    if len(set(names)) != len(names):
        raise ValueError(f"two rung modules declare the same rung name: {sorted(names)}")
    return rungs, tuple(m.__name__ for m, one in declared if one is None)
