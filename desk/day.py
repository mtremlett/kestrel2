"""day - THE DESK'S DAY: decide on the bars before it, size, send, and at its end reconcile
and publish one record. The same days run again from the same saved data give the same records."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import cache, partial
from pathlib import Path

from desk import (
    book,
    book_parts,
    day_money,
    day_parts,
    halt,
    incubation,
    notices,
    restop,
    strategy,
    tickets,
    venues,
)
from desk.broker import Broker, Crash, Disconnected, Fill, Restopping
from desk.clearance import BESIDE
from desk.day_hold import with_overheld
from desk.day_parts import HEADER as HEADER
from desk.day_parts import RECORDS as RECORDS
from desk.day_parts import Record as Record
from desk.day_parts import _alert as _alert
from desk.day_parts import _bare as _bare
from desk.day_parts import _barred, _due, _unreached, _unread
from desk.day_parts import _row as _row
from desk.day_parts import _watch as _watch
from desk.day_parts import records as records
from desk.day_parts import standing as standing
from desk.day_send import _answer, _working, resting, resting_since, rule_refusal, sold_refusal
from desk.day_send import _holders as _holders
from desk.day_send import _send as _send
from desk.day_send import refusal as refusal
from desk.day_told import _blocked_week, bank_rates
from desk.day_told import _currency as _currency
from desk.day_told import _interest as _interest
from desk.day_told import _peak_fall as _peak_fall
from desk.day_zoo import _stand_down as _stand_down_zoo
from desk.day_zoo import _yields as _yields
from desk.day_zoo import _zoo as _zoo
from desk.day_zoo import _zoo_full as _zoo_full
from desk.halt import Blocker
from desk.lines import LINES, TRADED, Line
from desk.orders import (
    BUYBACK,
    Aged,
    Order,
    Refused,
    Sale,
    Settings,
    expected_gain,
    five_room,
    gapped,
    order_id_of,
    pennies,
    size,
    stop_under,
    strategy_of,
    thin,
    traded_value,
)
from desk.risk import Exposure, Restart, Standing, restart_size
from desk.store import Bar
from desk.store_parts import upto
from desk.strategy import Action, Decision
from desk.trend import by_symbol


def run(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    broker: Restopping,
    settings: Settings,
    day: date,
    rates: Mapping[str, Decimal],
    strangers: bool = False,
) -> Record:
    """A whole day from the data saved by its end, the day's own bars in it: its orders are
    decided on the bars before the day alone, each stop is moved under its fill and a desk
    holding's thirds sold as each venue's round sells them (restop: on its lines whose last bar
    is its session before the day, dated that session), each third's answer on the day's list,
    and then its record is published."""
    before = day - timedelta(days=1)
    seen = {line: tuple(bars[: upto(bars, before)]) for line, bars in archive.items()}
    opens = {x.symbol: bars[-1].open for x, bars in archive.items() if bars and bars[-1].day == day}
    aged = dict.fromkeys(opens, (timedelta(0), timedelta(days=1)))  #: bought at the open itself
    step: list[book.Sent] = []  #: the day's orders and its thirds: the one cap, as the rounds'
    trade(
        root,
        seen,
        broker,
        settings,
        day,
        rates,
        strangers=strangers,
        live=opens,
        step=step,
        aged=aged,
    )
    first, due = len(step), {x: bars for x, bars in seen.items() if _due(x, bars, day)}
    for venue in sorted({line.venue for line in archive}):  #: (R-RUNNER-220, B2)
        fit = {line: bars for line, bars in due.items() if line.venue == venue}
        last = max((bars[-1].day for bars in fit.values()), default=before)
        restop.move(root, broker, archive, fit, settings, step, last, None, venue)
    for sent in step[first:]:
        _answer(root, day, sent)
    return publish(root, archive, broker, settings, day)


def publish(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    broker: Broker,
    settings: Settings,
    day: date,
) -> Record:
    """THE DAY'S RECORD, made at its end and kept (records). The book is set against the broker's as
    it stands then: lines that differ, or the ledger sold short (short), are named and the profit
    withheld, as for a fill owed its rate (day_parts.rate_owed). Else the profit is what the book
    gained since the last record that carried one: what it holds at the day's closes, less what that
    record kept it worth, with the money and costs of the fills no such record has counted: the
    profits add up to the ledger's, whatever was withheld or learned late. Beside it, over the same
    days, the capital's gain in the yardstick (lines.YARDSTICK, in pounds). Each session from the
    ledger's first fill has its own record, in order and once (_kept). Its halts that stood in a
    market's hours from their record (halt.costing), what the send path stopped from its list;
    a line held with no stop for all its shares is listed with the stop to put back (_bare)."""
    theirs = book.positions(root.parent / BESIDE)  #: conformance's own, as the morning check reads
    book_held, differ, unsure, stops = book.reckon(root, broker, day, theirs)
    differ = tuple(sorted({*differ, *short(root)}))
    kept = _kept(root, archive, day)
    start = (kept[0].day if kept else day) - timedelta(days=1)
    plain = ((r.day, r.worth, r.counted) for r in reversed(kept) if r.profit is not None)
    since, opened, counted = next(plain, (start, Decimal(0), 0))
    cash, costs = book.dealt(root, archive, day, since, counted)
    worth, refused = day_money.worth(root, archive, day, rate := book.pounds_per(root))
    owed = day_parts.rate_owed(root, archive, day, since, counted)  #: dealt leaves them out
    unlike, differ = differ, (*differ, *refused, *owed)  #: unlike the broker's: its side's blank
    profit = None if differ else pennies(worth - opened + cash - costs.total)
    held = day_money.market(archive, settings.capital, since, day)
    halts = tuple(h.at for h in halt.costing(root, day, archive)), halt.stopped(root, day)
    beside = day_money.beside(root, archive, day, rate, settings.capital, bank_rates(root, day))
    sides = day_parts.sides(root, archive, day, kept, unlike, set(owed.values()))
    record = Record(
        day,
        profit,
        costs.published(),
        held,
        differ,
        worth,
        sum(fill.day <= day for fill in book.fills(root)),
        *halts,
        *beside,
        *sides,
    )
    if record.stopped is not None:  #: a day nobody sent for has no list (halt.morning)
        _bare(root, day, book_held, unsure, stops)
    if not book_parts.add(root / RECORDS, HEADER, [_row(record)]):  #: kept before the heat or FX
        book._write(root / RECORDS, [HEADER, *(_row(r) for r in (*kept, record))])
    return record


def _kept(root: Path, archive: Mapping[Line, Sequence[Bar]], day: date) -> tuple[Record, ...]:
    """The records so far, the day being the next to have one. A day they have reached is
    refused: a record is made once. So is a day beyond a session with none: each has its
    own, from the day of the ledger's first fill. A session the desk missed gets its record
    from publish alone, its rates kept first (book.record_rates), never from a day run again."""
    kept = records(root)
    first = min((fill.day for fill in book.fills(root)), default=day)
    since = kept[-1].day if kept else min(first, day) - timedelta(days=1)
    if day <= since:
        raise ValueError(f"{day}: the records run to {since}, and one is never rewritten")
    traded = {on for line in archive for on in venues.sessions(line.venue, since, day)}
    if missed := sorted(traded - {since, day}):
        raise ValueError(f"{day}: no record yet for {missed}, and each session has its own")
    return kept


def trade(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    broker: Broker,
    settings: Settings,
    day: date,
    rates: Mapping[str, Decimal],
    tell: book.Tell | None = None,
    killed: frozenset[str] = frozenset(),
    strangers: bool = False,
    zoo: bool = False,
    live: Mapping[str, Decimal] | None = None,
    step: list[book.Sent] | None = None,
    incubating: Sequence[incubation.Incubated] = (),
    market: Mapping[str, Sequence[Bar]] | None = None,
    judged: list[Judged] | None = None,
    handed: tickets.Handed | None = None,
    aged: Mapping[str, Aged] | None = None,
) -> tuple[book.Sent, ...]:
    """The day's orders, after the market opens: each rule's decision on the session before; the
    sales first, then each buy sized from the book after the send before it. A line sold this
    morning is not bought again. A line the book is not the broker's on is refused its buy, and its
    sale where shares differ. Every signal has its answer, any not filled whole on the morning's
    list (halt.morning). Strangers go first, if set; killed buy nothing; the zoo, INCUBATE, handed
    last. rates: pounds per unit. step: the round's. market: index bars. judged: gets the Judged.
    aged: how old each live price is, for the gate; the desk's buy on one with none is refused."""
    lost = _stand_down(root, archive, broker, settings, tell)
    notices.tell_held(root, archive, day, tell)  #: on the ledger as just read, a lost link's too
    if lost:
        return _lost_round(root, archive, day, lost)
    _not_over(root, day)
    book.record_rates(root, day, rates)
    first = len(sent := [] if step is None else step)
    if strangers:
        _strangers(root, archive, broker, settings, day, tell, sent)
    holders = _holders(root, book.Side.DESK)  #: the desk's own, apart from the zoo's (zoo-own-side)
    due = {line.symbol: line for line, bars in archive.items() if _due(line, bars, day)}
    due, dropped = _priced(root, tuple(archive), every := due, rates, day, archive, live or {})
    decided = _decide(archive, due, holders, day)
    _hand_back(judged, len(every), decided, dropped, killed)
    try:
        _buy_back(root, broker, settings, (day, tell), every, archive, rates, sent)
        shown = (decided, due, archive, rates, sent, live, market, aged)
        _orders(root, broker, settings, day, tell, killed, *shown)
        apart = (root, broker, (day, tell), due, archive, rates, sent)
        _apart(zoo, incubating, *apart, market, (handed, settings, live), aged)
    except (Crash, book.Alarm) as dead:
        _unreached(root, day, decided, sent, dead)
        raise
    return tuple(sent[first:])


def _not_over(root: Path, day: date) -> None:
    """Refuse a day the ledger or the records have already passed."""
    if later := max((fill.day for fill in book.fills(root) if fill.day > day), default=None):
        raise ValueError(f"{day}: the day is over, the ledger holding a fill of {later}")
    if made := [record.day for record in records(root) if record.day >= day]:
        raise ValueError(f"{day}: the day is over, the records running to {made[-1]}")


@dataclass(frozen=True)
class Judged:
    """What a day looked at: the lines due, the strategy and line pairs it decided, each line it
    dropped with its reason, and the strategies barred from buying (killed)."""

    due: int
    pairs: int
    dropped: tuple[Fault, ...]
    barred: tuple[str, ...]


def _hand_back(
    judged: list[Judged] | None,
    due: int,
    decided: Sequence[Decision],
    dropped: tuple[Fault, ...],
    killed: frozenset[str],
) -> None:
    """Add the day's Judged to the list the caller gave, if any: the barred are the killed
    strategies that decided a buy."""
    if judged is not None:
        barred = sorted({d.strategy for d in decided if d.action is Action.BUY} & killed)
        judged.append(Judged(due, len(decided), dropped, tuple(barred)))


@dataclass(frozen=True)
class Fault:
    """One line's step this round that could not be done, and why: named once on the morning's
    list (halt.note), while every other line trades."""

    symbol: str
    why: str


def _priced(
    root: Path,
    lines: Sequence[Line],
    due: Mapping[str, Line],
    rates: Mapping[str, Decimal],
    day: date,
    archive: Mapping[Line, Sequence[Bar]],
    live: Mapping[str, Decimal],
) -> tuple[dict[str, Line], tuple[Fault, ...]]:
    """The lines due whose currency has a rate in pounds today and a price that can be traded: a
    close and a live price above 0 and under ten times the close. A line with none is a Fault, and
    with the lines no rule could decide (_unread) is named once on the morning's list, as is a
    line the ledger has sold short (short)."""
    shorts = short(root)
    rest = {symbol: line for symbol, line in due.items() if symbol not in shorts}
    faults = [Fault(symbol, shorts[symbol]) for symbol in sorted(due.keys() & shorts.keys())]
    for symbol, line in rest.items():
        close, now = archive[line][-1].close, live.get(symbol)
        if line.currency not in rates:
            why = f"no rate in pounds for {line.currency} on {day}"
        elif not _sane(close, now):
            why = f"its price is not tradeable (close {close}, live {now})"
        else:
            continue
        faults.append(Fault(symbol, f"{why}, so nothing sent for it"))
    bad = {f.symbol for f in faults}
    priced = {s: ln for s, ln in due.items() if s not in bad}
    _unread(root, lines, priced, day)
    listed = (halt.Blocked(f.symbol, Blocker.UNREAD, 0, f"{f.symbol}: {f.why}") for f in faults)
    halt.note(root, day, listed)  #: after _unread, which clears each line
    return priced, tuple(faults)


def _oversold(ledger: Sequence[Fill], symbol: str) -> str:
    """Each stop of the line whose fills sold more than its buy's shares, 'id sold 2 for a buy of
    1; ', so the fault points at its cause, not at every old sale. Only a stop names its buy (its id
    less '-stop'); a take-profit, exit or go-flat sale has no buy to judge it by: none is named."""
    bought, sold = Counter[str](), Counter[str]()
    for f in ledger:
        if f.symbol == symbol and f.quantity > 0:
            bought[f.order_id] += f.quantity
        elif f.symbol == symbol and f.order_id.endswith("-stop"):
            sold[f.order_id] -= f.quantity
    return "".join(
        f"{order} sold {n} for a buy of {bought[order.removesuffix('-stop')]}; "
        for order, n in sold.items()
        if n > bought[order.removesuffix("-stop")]
    )


def short(root: Path) -> dict[str, str]:
    """THE LINES THE LEDGER SELLS BEYOND THEIR BUYS (8 Dec, MSTR; pattern 20), each its own fault
    and why: its numbers and its sales' execution ids, as many ids as sales if the broker made each
    sale, fewer if one was booked twice. The desk is long only, so each is parked alone (_priced)
    and its record withheld (publish) until the book and the account agree."""
    ledger, faults = book.fills(root), dict[str, str]()
    for symbol in sorted(s for s, n in book.summed(root).items() if n < 0):
        sales = [f.execution_id for f in ledger if f.symbol == symbol and f.quantity < 0]
        sold = -sum(f.quantity for f in ledger if f.symbol == symbol and f.quantity < 0)
        bought = sum(f.quantity for f in ledger if f.symbol == symbol and f.quantity > 0)
        whose = "the broker made each" if len(set(sales)) == len(sales) else "one booked twice"
        faults[symbol] = (
            f"{_oversold(ledger, symbol)}the ledger sells {sold} but bought {bought} of {symbol}, "
            "the desk long only: "
            f"{len(sales)} sales under {len(set(sales))} execution ids "
            f"({', '.join(sorted(set(sales)))}), {whose}; nothing sent for it until the book and "
            "the account agree"
        )
    return faults


def _buy_back(
    root: Path,
    broker: Broker,
    settings: Settings,
    told: tuple[date, book.Tell | None],
    due: Mapping[str, Line],
    archive: Mapping[Line, Sequence[Bar]],
    rates: Mapping[str, Decimal],
    sent: list[book.Sent],
) -> None:
    """A LINE THE LEDGER HOLDS SHORT IS BOUGHT BACK TO FLAT by the day's own step (8 Dec, MSTR; the
    desk long only), once a day under one id, kept signal to fill (book.intend, chain), through
    the one send path: the gate buys it to flat and no further, and nothing goes unless the account
    is short as well (book.send; a sale booked twice is the book's, never a trade). Parked meanwhile
    (_priced); a line not due, with no rate in pounds or no close above 0, waits."""
    day, tell = told
    for symbol, held in sorted(book.summed(root).items()):
        line = due.get(symbol)
        if held >= 0 or line is None or line.currency not in rates or archive[line][-1].close <= 0:
            continue
        bar, name = archive[line][-1], f"{day:%Y%m%d}-{BUYBACK}-{line.symbol}"
        stop, fx = stop_under(line, bar.close), rates[line.currency]
        back = Order(name, line, -held, bar.close, fx, stop, session=bar.day)
        made = book.intend(root, name, (BUYBACK, line.symbol, bar.day), bar)
        answer = _answer(root, day, _send(root, broker, back, settings, tell, None, round_=sent))
        book.chain(root, made, answer)
        sent.append(answer)


def _sane(close: Decimal, live: Decimal | None) -> bool:
    """A close above 0, and a live price (if any) between a tenth and ten times it, either way a
    pence-for-pounds slip."""
    return close > 0 and (live is None or close / 10 < live < 10 * close)


def _desks(due: Mapping[str, Line]) -> dict[str, Line]:
    """The lines due today the desk's own rules decide on: all but those the master trades beyond
    the desk's own lines (lines.TRADED), which the zoo's rules alone trade (_zoo)."""
    zoos = {x.symbol for x in TRADED} - {x.symbol for x in LINES}
    return {symbol: line for symbol, line in due.items() if symbol not in zoos}


def _apart(
    zoo: bool,
    incubating: Sequence[incubation.Incubated],
    root: Path,
    broker: Broker,
    told: tuple[date, book.Tell | None],
    due: Mapping[str, Line],
    archive: Mapping[Line, Sequence[Bar]],
    rates: Mapping[str, Decimal],
    sent: list[book.Sent],
    market: Mapping[str, Sequence[Bar]] | None = None,
    board: tuple[tickets.Handed | None, Settings, Mapping[str, Decimal] | None] | None = None,
    aged: Mapping[str, Aged] | None = None,
) -> None:
    """The rounds that stand apart from the desk's, after its own orders: the zoo's if its switch
    is on (_zoo), then each INCUBATE rule handed, on its own book line (incubation.trade), then the
    judged strategies' tickets handed, with their live prices' ages (tickets.trade)."""
    if zoo:
        _zoo(root, broker, *told, due, archive, rates, sent, market)
    else:
        _stand_down_zoo(root, broker, told, archive, sent)
    incubation.trade(root, broker, told, due, archive, rates, sent, incubating, market)
    if board is not None:
        tickets.trade(root, broker, told, due, archive, rates, sent, board, market, aged)


def _stand_down(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    broker: Broker,
    settings: Settings,
    tell: book.Tell | None,
) -> Disconnected | None:
    """The Disconnected if the link broke reading the fills (_lost_round). STP-10: a stop that
    sold, since the last record, at a loss past GAP_LOSS of the capital (orders.gapped) halts
    buying, once for each such sale, until he lifts it. The loss is read
    from the stop's fill against its buy's price, in the pounds of the buy's day."""
    try:
        book.collect(root, broker, archive, settings, tell)  #: the stops the open sold, judged
    except Disconnected as lost:
        return lost
    lines, fills = {line.symbol: line for line in archive}, book.fills(root)
    buys = {f.order_id: f for f in fills if f.quantity > 0}
    since = kept[-1].day if (kept := records(root)) else date.min
    for sale in fills:
        buy = buys.get(sale.order_id.removesuffix("-stop"))
        if sale.quantity >= 0 or sale.day <= since or buy is None or sale.symbol not in lines:
            continue
        line = lines[sale.symbol]
        paid, rate = buy.price, book.rate(root, line.currency, buy.day)
        priced = Order(buy.order_id, line, -sale.quantity, paid, rate, stop_under(line, paid))
        why = halt.gap_why(sale.order_id, sale.price)
        if gapped(priced, sale.price, settings) and not halt.gaps_on(root, sale.order_id):
            halt.stop(root, broker, datetime.now(UTC), why, by=halt.GAP_CALLER)
            if tell:
                tell(f"gap {sale.order_id}", f"{why}. Buying is halted until he lifts it.")
    return None


def _decide(
    archive: Mapping[Line, Sequence[Bar]],
    due: Mapping[str, Line],
    holders: Mapping[str, tuple[str, date]],
    day: date,
) -> tuple[Decision, ...]:
    """Every rule's decision on the lines due, and a sale for each five-times line held ten
    trading days (day_hold)."""
    decided = strategy.today(
        {symbol: archive[line] for symbol, line in _desks(due).items()},
        {symbol: holder for symbol, (holder, _) in holders.items() if symbol in due},
        opened={symbol: on for symbol, (_, on) in holders.items()},
    )
    return with_overheld(decided, holders, due, day)


def _lost_round(
    root: Path, archive: Mapping[Line, Sequence[Bar]], day: date, lost: Disconnected
) -> tuple[book.Sent, ...]:
    """THE LINK LOST READING THE FILLS AT THE ROUND'S START, nothing sent: a gap unjudged lets no
    buy go, the stops at the broker guard each holding. Each signal goes on the morning's list
    under BROKER with the gateway's words, decided again next round; the day goes on."""
    due = {line.symbol: line for line, bars in archive.items() if _due(line, bars, day)}
    decided = _decide(archive, due, _holders(root, book.Side.DESK), day)
    _unreached(root, day, decided, (), lost)
    return ()


def _orders(
    root: Path,
    broker: Broker,
    settings: Settings,
    day: date,
    tell: book.Tell | None,
    killed: frozenset[str],
    decided: Sequence[Decision],
    due: Mapping[str, Line],
    archive: Mapping[Line, Sequence[Bar]],
    rates: Mapping[str, Decimal],
    sent: list[book.Sent],
    live: Mapping[str, Decimal] | None,
    market: Mapping[str, Sequence[Bar]] | None = None,
    aged: Mapping[str, Aged] | None = None,
) -> None:
    """The sales, the zoo's yields (_yields), then the buys, each added to sent, live sizing it."""
    desks = book.own(root, book.positions(root), book.Side.DESK)  #: its shares alone, not the zoo's
    for d in (d for d in decided if d.action is Action.SELL):  #: by the rule that holds it
        sale = Sale(order_id_of(d), due[d.symbol], desks[d.symbol], session=d.day)
        bar = archive[sale.line][-1]
        made = book.intend(root, sale.order_id, (d.strategy, d.symbol, d.day), bar)
        answer = _answer(root, day, _send(root, broker, sale, settings, tell, None, round_=sent))
        book.chain(root, made, answer)
        sent.append(answer)
    _yields(root, broker, settings, (day, tell), decided, archive, sent)  #: none without the zoo
    _alert(root, day, settings, tell)
    _peak_fall(root, day, settings, tell)
    _currency(root, archive, day, tell)
    _interest(root, archive, day, settings, tell)
    _blocked_week(root, archive, day, tell and partial(_once_a_week, root, tell))
    watch = partial(_watch, root, archive, rates)  #: read again at each buy
    waiting = cache(partial(resting, root, broker, day))  #: read once, at the first buy
    back = cache(partial(day_parts.restart, root, settings, day, by_symbol(archive, market)))
    thins = list[str]()  #: the buys flagged THIN, told together once the buys are done
    try:  #: a round that dies part way still tells those already at the broker
        for d in (d for d in decided if d.action is Action.BUY):
            bar = archive[line := due[d.symbol]][-1]
            price = bar.close, rates[line.currency]
            args = (root, broker, d, line, price, settings, day, tell, watch, archive[line], sent)
            now, old = (live or {}).get(d.symbol), (aged or {}).get(d.symbol)
            made = book.intend(root, order_id_of(d), (d.strategy, d.symbol, d.day), bar)
            buy = (
                _barred(d) if d.strategy in killed else _buy(*args, now, waiting, thins, back, old)
            )
            answer = _answer(root, day, buy)
            book.chain(root, made, answer)
            sent.append(answer)
    finally:
        _thin_told(tell, thins, sent)


def _thin_told(tell: book.Tell | None, thins: Sequence[str], sent: Sequence[book.Sent]) -> None:
    """TRD-10: one message naming each flagged buy that filled or still works at the broker; a
    refused one is not named."""
    out = {a.order_id for a in sent if a.filled or _working(a.reason or "")}
    if tell and (names := [name for name in thins if name in out]):
        said = "expects under twice its" if len(names) == 1 else "each expect under twice their"
        words = f"THIN: {', '.join(names)} {said} round-trip cost; sent anyway."
        tell(f"thin {' '.join(names)}", words)


def _strangers(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    broker: Broker,
    settings: Settings,
    day: date,
    tell: book.Tell | None,
    sold: list[book.Sent],
) -> None:
    """THE POSITIONS THE DESK DID NOT MAKE (TRD-06): each is named (told, and on the morning's
    list when it cannot be sold), booked at its line's last close, sold at the market as the
    round's first sales, under its one cap, their answers added to sold. A name in no line of
    the desk's is left for a hand."""
    try:  #: a blip sells no stranger this round, named once; the desk's orders go on
        found = dict(book.strangers(root, broker))
    except Disconnected as lost:
        name = f"{day:%Y%m%d}-strangers"
        halt.note(root, day, [halt.Blocked(name, Blocker.BROKER, 0, f"{name}: {lost}")])
        return
    lines = {line.symbol: line for line in archive}
    listed = halt.morning(root, day).values() if halt.stopped(root, day) is not None else ()
    old = [b.order_id for blocked in listed for b in blocked if "-stranger-" in b.order_id]
    idle = [b.order_id for blocked in listed for b in blocked if "not reached" in b.reason]
    gone = [i for i in old if i.split("-stranger-")[1] not in found]
    #: a read again clears a blip
    halt.note(root, day, (), idle + gone + [f"{day:%Y%m%d}-strangers"])
    for name, shares in found.items():
        tell and tell("stranger", f"{name}: {shares} shares the desk did not buy; selling them")
        if (line := lines.get(name)) and archive[line]:
            book.adopt(root, line, shares, archive[line][-1].close, day)
        else:
            why = f"{name}: {shares} shares the desk did not buy, in no line it has bars for"
            halt.note(
                root, day, [halt.Blocked(f"{day:%Y%m%d}-stranger-{name}", Blocker.BOOK, 0, why)]
            )
    mine = [f for f in book.fills(root) if strategy_of(f.order_id) == "stranger"]
    for name in sorted({f.symbol for f in mine} & lines.keys()):  #: those a sale left whole too
        if (shares := sum(f.quantity for f in mine if f.symbol == name)) > 0:
            sale = Sale(f"{day:%Y%m%d}-stranger-{name}", lines[name], shares, session=day)
            made = book.intend(root, sale.order_id, ("stranger", name, day), archive[sale.line][-1])
            answer = _send(root, broker, sale, settings, tell, None, round_=sold)
            sold.append(_answer(root, day, answer))
            book.chain(root, made, answer)


def _buy(
    root: Path,
    broker: Broker,
    d: Decision,
    line: Line,
    price: tuple[Decimal, Decimal],
    settings: Settings,
    day: date,
    tell: book.Tell | None,
    watch: Callable[[str], tuple[Exposure, dict[str, tuple[float, ...]]]] | None = None,
    bars: Sequence[Bar] = (),
    round_: Sequence[book.Sent] = (),
    market: Decimal | None = None,
    waiting: Callable[[], Mapping[str, int]] | None = None,
    thins: list[str] | None = None,
    back: Callable[[], Restart | str | None] | None = None,
    aged: Aged | None = None,
) -> book.Sent:
    """One rule's buy, sized on its own side's holdings (book.side, as the send gates it) at the
    line's last close and the day's rate, and its live price (market); the age of the price it is
    sized on (aged) goes to the gate. Not bought, and said so: a line held or sold this morning,
    or one no ISA can hold or no retail customer may buy (rule_refusal): no trend or index filter
    the five's published rules do not name (his 18 Dec). After a big fall the gate asks the restart
    rule (back); one that cannot be read buys nothing."""
    now, name = book.positions(root), order_id_of(d)
    if no := rule_refusal(root, name, line, now, bars):
        return book.Sent(name, 0, *no)
    if no := sold_refusal(root, name, d.symbol, day, ("desk",)):
        return book.Sent(name, 0, *no)
    traded = traded_value(bars, price[1])  #: sized by it, and asked again at the gate
    try:
        late = {**waiting(), **resting_since(round_)} if waiting else {}
        mine = {**late, **book.side(root, now, name)}
        part = _part_of_room(standing(root, day))  #: half after his release of a big fall
        room_of = five_room(settings, d.day)
        order = size(d, line, *price, room_of, mine, market, traded, part=part)
        closed = day_parts.closed_age(line, bars[-1].day, day) if bars else None  #: its close
        order = replace(order, aged=closed if market is None else aged)
    except Refused as refused:  #: the gate's answer, kept with the day's others
        return book.Sent(name, 0, str(refused), Blocker.GATE)
    except Disconnected as lost:  #: a resting buy not read: nothing is bought past it
        return book.Sent(name, 0, str(lost), Blocker.BROKER)
    if isinstance(again := back() if back else None, str):
        return book.Sent(name, 0, f"{name}: no buy after a big fall, {again}", Blocker.GATE)
    if thins is not None and thin(order, expected_gain(bars, order)):  #: TRD-10: never skipped
        thins.append(name)
    pounds, moves = watch(d.symbol) if watch else (None, None)
    stands = replace(standing(root, day), restart=again)
    return _send(root, broker, order, settings, tell, stands, pounds, moves, round_, traded)


def _part_of_room(stands: Standing) -> Decimal:
    """The share of its room a buy is sized to: the whole, or risk.restart_size's once buying
    began again after a big fall, so a buy is made smaller and not only refused at the gate."""
    if (back := stands.resumed) is None:
        return Decimal(1)
    return restart_size(
        days_since_restart=back.days_since_restart,
        worth=back.worth,
        restarted_at=back.restarted_at,
    )


def _once_a_week(root: Path, tell: book.Tell, name: str, words: str) -> None:
    """A week's message ONCE, whichever round asks (RB-1146): kept only once tell returns."""
    kept = root / "blocked-told"
    if not kept.exists() or kept.read_text("utf-8") != name:  # bounded: one message's name
        tell(name, words)
        kept.write_text(name, "utf-8")
