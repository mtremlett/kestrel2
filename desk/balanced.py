"""balanced - THE PLAIN FOUR-ASSET HOLDING (RB-1007, his yes of 27 Dec; his 29 Dec: invested in
full, on paper, no borrowing). The pot's free cash is shared between the four, each line weighed
one over its yearly swing over the last 252 trading days, read only from the closes up to the last
month end (_aims). Each line not held is then bought once, through the desk's one send (trade,
RB-1008). On the month's first session the lines held are first re-set to their aims, sales
before buys (_reset, RB-1011), one the day's order cap put off owed on the month's later days
(_owed, RB-1253); a line sold since the month end waits for the next one.
equal_risk_shares is the older risk-capped sizing, kept for the replay (lab)."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from decimal import Decimal
from functools import cache, partial
from pathlib import Path

from desk import book, halt, venues
from desk.broker import Broker, Disconnected
from desk.day_parts import (
    RULE_UNANSWERED,
    _due,
    _watch,
    closed_age,
    records,
    restart,
    standing,
)
from desk.day_send import _answer, _send, resting, resting_since, rule_refusal, sold_refusal
from desk.halt import Blocker
from desk.lines import TRADED, Line
from desk.orders import (
    BALANCED_WORD as BALANCED_WORD,
)
from desk.orders import (
    ZOO_ROOM,
    Order,
    Refused,
    Sale,
    Settings,
    size,
    strategy_of,
    traded_value,
)
from desk.orders_size import room
from desk.risk import TRADING_DAYS_A_YEAR, Restart, restart_size, shares_for_risk, volatility
from desk.store import Bar
from desk.strategy import Action, Decision
from desk.trend import by_symbol

#: his yes of 27 Dec: the four lines, bought in this order
BALANCED_LINES = tuple(
    next(ln for ln in TRADED if ln.symbol == s) for s in ("VUAG", "SGLN", "CMOD", "IDTL")
)
#: the switch: a file of this name in the desk's folder (RB-1009 reads it)
BALANCED_SWITCH = "BALANCED"
KEPT_CASH = Decimal("0.02")  #: his 29 Dec: 2 in 100 of the pot kept as cash, never bought
RESET_BAND = Decimal("0.02")  #: a line this share of the capital or less from its aim is not traded

Closes = Sequence[tuple[date, Decimal]]


@dataclass(frozen=True)
class Sized:
    """Whole shares per line, or the lines with too few closes (and then nothing is sized)."""

    shares: Mapping[str, int] = field(default_factory=dict)
    short: tuple[str, ...] = ()


def switched_on(root: Path) -> tuple[str, ...]:
    """The holding's four while its switch file is in the desk's folder, else none."""
    return tuple(ln.symbol for ln in BALANCED_LINES) if (root / BALANCED_SWITCH).exists() else ()


def _month_end(on: date) -> date:
    return on.replace(day=1) - timedelta(days=1)


def _swing(name: str, closes: Closes, upto: date) -> Decimal:
    """The line's yearly swing over its last 252 daily returns up to the month end."""
    seen = [p for d, p in closes if d <= upto][-TRADING_DAYS_A_YEAR - 1 :]
    returns = tuple(float(b / a - 1) for a, b in zip(seen, seen[1:], strict=False))
    swing = volatility(returns) * Decimal(TRADING_DAYS_A_YEAR).sqrt()
    if swing <= 0:
        raise ValueError(f"{name}: its closes up to {upto} never move, its swing cannot weigh it")
    return swing


def equal_risk_shares(
    closes: Mapping[str, Closes],
    stops: Mapping[str, Decimal],
    held: Mapping[str, Decimal],
    capital: Decimal,
    cap: Decimal,
    on: date,
) -> Sized:
    """The whole shares of each line, priced at its month-end close: pounds in proportion to one
    over its swing, scaled so shares x (price - stop) plus the held pounds at risk use the room
    under cap x capital, never past it. A line with under 253 closes to the month end is named
    and nothing at all is sized. A stop at or over its price raises, naming the line."""
    upto = _month_end(on)
    seen = {s: [p for d, p in c if d <= upto] for s, c in closes.items()}
    if short := tuple(sorted(s for s, c in seen.items() if len(c) <= TRADING_DAYS_A_YEAR)):
        return Sized(short=short)
    price = {s: c[-1] for s, c in seen.items()}
    if over := sorted(s for s in seen if stops[s] >= price[s]):
        raise ValueError(f"{', '.join(over)}: a stop at or over its month-end close")
    swing = {s: _swing(s, c, upto) for s, c in closes.items()}
    room = max(capital * cap - sum(held.values(), Decimal(0)), Decimal(0))
    if room == 0:
        return Sized({s: 0 for s in swing})
    risk_a_weight = sum((price[s] - stops[s]) / (price[s] * v) for s, v in swing.items())
    scale = room / risk_a_weight
    return Sized({s: shares_for_risk(scale, price[s], v) for s, v in swing.items()})


def weighed(free: Decimal, swings: Mapping[str, Decimal]) -> dict[str, Decimal]:
    """Free pounds shared between the lines by one over each swing (his 29 Dec): each line's
    pounds in proportion to 1 / swing, the whole summing to free."""
    ease = {s: Decimal(1) / v for s, v in swings.items()}
    total = sum(ease.values(), Decimal(0))
    return {s: free * w / total for s, w in ease.items()}


#: the shares and pounds aimed at, or each line not sized and why
Aims = dict[str, tuple[int, Decimal]] | list[tuple[Line, str]]
_Back = Callable[[], Restart | str | None]  #: what the restart rule reads, once a round
_Why = tuple[Line, str, Blocker]  #: a line not bought, why, and what stood in its way


def trade(
    root: Path,
    broker: Broker,
    told: tuple[date, book.Tell | None],
    saved: Mapping[Line, Sequence[Bar]],
    rates: Mapping[str, Decimal],
    sent: list[book.Sent],
    settings: Settings,
) -> None:
    """THE FOUR LINES' BUYS (RB-1008): each line the desk's own side does not hold, nor has a buy
    still working at the broker (resting: the line is held, never bought twice), is sized at its
    equal-risk shares (_aims) and refused by every rule's refusals (_sized), then sent once through
    the one send under every check of its gate: the book's standing, the pounds each market
    controls, the daily moves, the pounds the line traded and, after a big fall, the restart rule
    (_asked). Each answer goes on the morning's list and into sent. A line short of bars, not due
    on the day or without a rate is named on the list under UNREAD, a link lost reading the buys
    still working under BROKER, and then none of the four is bought."""
    day, tell = told
    stopped = _sold_since(root, _month_end(day))
    back = cache(partial(restart, root, settings, day, by_symbol(saved)))
    eve = [
        d
        for d in venues.sessions(BALANCED_LINES[0].venue, day - timedelta(days=14), day)
        if d < day
    ][-1]
    try:  #: a buy still working at the broker is held: never sent twice, nor past the lines cap
        _reset(root, broker, (day, eve), tell, saved, rates, sent, settings, back)
        earlier = resting(root, broker, day)  #: the earlier days', read once
        at_work = book.working(root, broker, day)  #: the pounds of every buy still working
        aims = _aims(root, saved, rates, (day, eve), settings, at_work)
        why = [] if isinstance(aims, dict) else [(ln, w, Blocker.UNREAD) for ln, w in aims]
    except Disconnected as lost:  #: a resting buy not read: none of the four is bought past it
        earlier, aims, why = {}, {}, [(ln, str(lost), Blocker.BROKER) for ln in BALANCED_LINES]
    if why or not isinstance(aims, dict):
        _none(root, (day, eve), sent, why)
        return
    for line in BALANCED_LINES:  #: read again at each buy: this pass's own working buys are held
        late = {**earlier, **resting_since(sent)}
        held = {**late, **book.own(root, book.positions(root), book.Side.DESK)}
        if line.symbol in late or line.symbol in stopped or held.get(line.symbol):
            continue
        bars, fx = saved[line], rates[line.currency]
        made = book.intend(root, _name(eve, line), (BALANCED_WORD, line.symbol, eve), bars[-1])
        answer = _sized(root, (line, bars, fx, aims[line.symbol]), (eve, day), held, settings)
        if isinstance(answer, Order):
            answer = _asked(root, broker, told, answer, (saved, rates), sent, settings, back)
        sent.append(_answer(root, day, answer))
        book.chain(root, made, answer)  #: signal, intent, answer: traced end to end (canon B5)


def _asked(
    root: Path,
    broker: Broker,
    told: tuple[date, book.Tell | None],
    order: Order | Sale,
    read: tuple[Mapping[Line, Sequence[Bar]], Mapping[str, Decimal]],
    sent: Sequence[book.Sent],
    settings: Settings,
    back: _Back,
) -> book.Sent:
    """One order through the one send, under every check of its gate. After a big fall a buy, never
    a sale, asks the restart rule (back) as the desk's own do; one that cannot be read refuses,
    and so does a newest record with no profit (_blank)."""
    (day, tell), (saved, rates), line = told, read, order.line
    again = back() if isinstance(order, Order) else None
    blank = _blank(root) if isinstance(order, Order) else None
    if isinstance(again, str) or blank:
        why = f"no buy after a big fall, {again}" if isinstance(again, str) else blank
        why = f"{order.order_id}: {why}: {RULE_UNANSWERED}"
        return book.Sent(order.order_id, 0, why, Blocker.GATE)
    pounds, moves = _watch(root, saved, rates, line.symbol)
    stands = replace(standing(root, day), restart=again)
    traded = traded_value(saved[line], rates[line.currency])
    return _send(root, broker, order, settings, tell, stands, pounds, moves, sent, traded)


def _blank(root: Path) -> str | None:
    """The holding's own refusal: the newest record has neither a profit nor the desk's side."""
    last = records(root)[-1:]
    if not last or last[0].profit is not None or last[0].own is not None:
        return None
    return f"no buy, the record of {last[0].day} has no profit"


def _sold_since(root: Path, since: date) -> set[str]:
    """The lines the holding sold after `since`: bought back at the next re-set, not before."""
    return {
        f.symbol
        for f in book.fills(root)
        if f.quantity < 0 and f.day > since and strategy_of(f.order_id) == BALANCED_WORD
    }


def month_end_reset(
    aim: Mapping[str, int],
    held: Mapping[str, int],
    price: Mapping[str, Decimal],
    band: Decimal,
) -> list[tuple[str, int]]:
    """The shares to sell (under 0) or buy of each line more than `band` pounds from its aim,
    every sale before any buy (RB-1011)."""
    gaps = ((s, n - held.get(s, 0)) for s, n in aim.items())
    return sorted(((s, n) for s, n in gaps if abs(n) * price[s] > band), key=lambda o: o[1] > 0)


def _reset(
    root: Path,
    broker: Broker,
    days: tuple[date, date],
    tell: book.Tell | None,
    saved: Mapping[Line, Sequence[Bar]],
    rates: Mapping[str, Decimal],
    sent: list[book.Sent],
    settings: Settings,
    back: _Back,
) -> None:
    """THE MONTH-END RE-SET of the lines held (month_end_reset), priced at the month-end close,
    each through the one send, of the lines due it (_owed); a line not held is the daily buy's, and
    one bought today or with a buy still working is left alone. Aims that cannot be had are named
    by the daily buy, which reads them next; a link lost here is its caller's."""
    day, eve = days
    if not (due := _owed(root, days)):
        return
    late = resting(root, broker, day)
    aims = _aims(root, saved, rates, days, settings, book.working(root, broker, day), every=True)
    if not isinstance(aims, dict):
        return
    own = book.own(root, book.positions(root), book.Side.DESK)
    new = {f.symbol for f in book.fills(root) if f.quantity > 0 and f.day == day}  #: sized today
    mine = {
        s: own[s] for s in aims if s in due and own.get(s, 0) > 0 and s not in late and s not in new
    }
    lines = {ln.symbol: ln for ln in BALANCED_LINES}
    price = {s: _close(saved[lines[s]], day) * rates[lines[s].currency] for s in aims}
    aim = {s: aims[s][0] for s in mine}
    put_off = False  #: a sale of this pass the order cap carried: its cash is not there yet
    for symbol, n in month_end_reset(aim, mine, price, settings.capital * RESET_BAND):
        line, bars = lines[symbol], saved[lines[symbol]]
        fx, name = rates[line.currency], _name(eve, line)
        made = book.intend(root, name, (BALANCED_WORD, symbol, eve), bars[-1])
        answer: Order | Sale | book.Sent = (
            Sale(name, line, -n, session=eve)
            if n < 0
            else _top_up(root, broker, (line, bars, fx), (eve, day), aims, price, settings, put_off)
        )
        if not isinstance(answer, book.Sent):
            answer = _asked(root, broker, (day, tell), answer, (saved, rates), sent, settings, back)
        put_off |= n < 0 and answer.blocker is Blocker.CARRIED
        sent.append(_answer(root, day, answer))
        book.chain(root, made, answer)


def _top_up(
    root: Path,
    broker: Broker,
    priced: tuple[Line, Sequence[Bar], Decimal],
    days: tuple[date, date],
    aims: Mapping[str, tuple[int, Decimal]],
    price: Mapping[str, Decimal],
    settings: Settings,
    put_off: bool,
) -> Order | book.Sent:
    """A held line's top-up, sized to the cash there (_affordable). With none for one share while a
    sale of this re-set was put off, and no other refusal of its own, it is CARRIED as that sale
    is, so _owed owes it too."""
    (line, _, _), (eve, day) = priced, days
    held = book.own(root, book.positions(root), book.Side.DESK)
    cash = _affordable(root, broker, day, line.symbol, aims, price)
    waits = put_off and cash[0] <= held.get(line.symbol, 0)
    aim = aims[line.symbol] if waits else cash
    answer = _sized(root, (*priced, aim), days, held, settings)
    if not waits or isinstance(answer, book.Sent):
        return answer
    name = _name(eve, line)
    why = f"{name}: not sent today, it waits for the sale that pays for it, put off today"
    return book.Sent(name, 0, why, Blocker.CARRIED)


def _owed(root: Path, days: tuple[date, date]) -> set[str]:
    """The lines due a re-set today: on the month's first session all four; later those held at the
    month end whose re-set that first session the order cap put off, or whose top-up waited for a
    sale so put off (_top_up; both CARRIED on the chain), or which the restart rule could not
    answer (RULE_UNANSWERED on its list), none of whose shares the holding has done since."""
    day, last = days
    if last.month != day.month:
        return {ln.symbol for ln in BALANCED_LINES}
    end = _month_end(day)
    eve = venues.sessions(BALANCED_LINES[0].venue, end - timedelta(days=14), end)[-1]
    mine = [f for f in book.fills(root) if strategy_of(f.order_id) == BALANCED_WORD]
    before = [(f.symbol, f.quantity) for f in mine if f.day <= end]
    off = {
        x.symbol
        for x in book.links(root)
        if (x.strategy, x.session, x.blocker) == (BALANCED_WORD, eve, Blocker.CARRIED.name)
    }
    first = venues.sessions(BALANCED_LINES[0].venue, end + timedelta(days=1), day)[0]
    if (root / halt.BLOCKED / f"{first}.csv").exists():  #: none: nothing was refused
        off |= {
            b.order_id.split("-")[2]
            for b in halt.morning(root, first)[Blocker.GATE]
            if b.order_id.startswith(f"{eve:%Y%m%d}-{BALANCED_WORD}-")
            and RULE_UNANSWERED in b.reason
        }
    off -= {f.symbol for f in mine if f.day > end}
    return {s for s in off if sum(n for held, n in before if held == s) > 0}


def _close(bars: Sequence[Bar], day: date) -> Decimal:
    """The line's close at the month end before `day`."""
    return [b.close for b in bars if b.day <= _month_end(day)][-1]


def _affordable(
    root: Path,
    broker: Broker,
    day: date,
    symbol: str,
    aims: Mapping[str, tuple[int, Decimal]],
    price: Mapping[str, Decimal],
) -> tuple[int, Decimal]:
    """A top-up's aim held to the cash left: the four's aims in pounds less their shares held, at
    the month-end price, and their buys still working. So a line left over its aim inside the band,
    or a sale not filled, is never bought again elsewhere."""
    own = book.own(root, book.positions(root), book.Side.DESK)
    working = book.working(root, broker, day).items()
    left = sum((p - own.get(s, 0) * price[s] for s, (_, p) in aims.items()), Decimal(0))
    left -= sum(v for i, v in working if i.split("-")[2] in aims)
    shares, pounds = aims[symbol]
    return min(shares, own.get(symbol, 0) + int(max(left, Decimal(0)) / price[symbol])), pounds


def _none(root: Path, days: tuple[date, date], sent: list[book.Sent], why: Sequence[_Why]) -> None:
    """None of the four is bought: each named on the morning's list and in sent, and why."""
    day, eve = days
    for line, said, kind in why:
        sent.append(_answer(root, day, book.Sent(_name(eve, line), 0, said, kind)))


def _name(eve: date, line: Line) -> str:
    return f"{eve:%Y%m%d}-{BALANCED_WORD}-{line.symbol}"


def _priced(
    root: Path, shares: Mapping[str, int], rates: Mapping[str, Decimal]
) -> tuple[dict[str, Decimal], tuple[str, ...]]:
    """Each line's shares in pounds, at its newest buy's price and the day's rate; a line whose
    price or rate is not known is named, never counted as nothing."""
    paid = {f.symbol: f.price for f in book.fills(root) if f.quantity > 0}
    listed = {x.symbol: x.currency for x in TRADED}
    unknown = tuple(sorted(s for s in shares if s not in paid or listed.get(s) not in rates))
    priced = {s: n * paid[s] * rates[listed[s]] for s, n in shares.items() if s not in unknown}
    return priced, unknown


def _others(
    root: Path, at_work: Mapping[str, Decimal], rates: Mapping[str, Decimal]
) -> tuple[Decimal, Decimal, Decimal, tuple[str, ...]]:
    """What the pot's lines cost (his 29 Dec), held or working: the four's own (the holding's
    spend, taken off the cash its lines may still buy with), the other lines', and the zoo's (its
    allowance less this is unused). A line whose price or rate is not known is named by the caller,
    which refuses the four on it."""
    four = {ln.symbol for ln in BALANCED_LINES}
    held = {s: n for s, n in book.positions(root).items() if n > 0}
    priced, unknown = _priced(root, held, rates)
    zoo, _ = _priced(root, book.own(root, held, book.Side.ZOO), rates)  #: a part of held: named
    inside = {i: v for i, v in at_work.items() if i.split("-")[2] in four}
    outside = {i: v for i, v in at_work.items() if i not in inside}
    own = sum((v for s, v in priced.items() if s in four), Decimal(0))
    rest = sum((v for s, v in priced.items() if s not in four), Decimal(0))
    zoo_working = sum(
        (v for i, v in outside.items() if book.side_of(i) is book.Side.ZOO), Decimal(0)
    )
    spent = own + sum(inside.values(), Decimal(0))
    others = rest + sum(outside.values(), Decimal(0))
    return spent, others, sum(zoo.values(), Decimal(0)) + zoo_working, unknown


def _unfit(
    saved: Mapping[Line, Sequence[Bar]], rates: Mapping[str, Decimal], days: tuple[date, date]
) -> list[tuple[Line, str]]:
    """Each of the four not due on the day (no bar of the session before), or with no rate in
    pounds, and why: none of the four is bought then."""
    (day, eve), none = days, "so none of the four is bought"
    due = [
        (ln, f"{_name(eve, ln)}: no bar of {eve}, {none}")
        for ln in BALANCED_LINES
        if not _due(ln, saved.get(ln, ()), day)
    ]
    return due + [
        (ln, f"{_name(eve, ln)}: no rate in pounds for {ln.currency}, {none}")
        for ln in BALANCED_LINES
        if ln.currency not in rates
    ]


def _aims(
    root: Path,
    saved: Mapping[Line, Sequence[Bar]],
    rates: Mapping[str, Decimal],
    days: tuple[date, date],
    settings: Settings,
    at_work: Mapping[str, Decimal],
    every: bool = False,
) -> Aims:
    """The shares and pounds aimed at of each of the four (his 29 Dec): the pot's cash, the capital
    less KEPT_CASH, less what the other lines cost held or working, less the zoo's unused allowance
    (ZOO_ROOM less the zoo's own cost, held or working). From it the four's own held and working
    cost comes off, and the lines not yet held or working share the rest, one over each swing
    (weighed); each line's shares are the whole ones its pounds buy at its month-end close. So the
    four together never pass the pot, however the buys fall across rounds. Else each line that
    cannot be sized, and why: one not due on the day, one without a rate, one short of bars, or a
    cost of another line that is not known. every: each of the four's whole aim, held or not."""
    (day, eve), none = days, "so none of the four is bought"
    if unfit := _unfit(saved, rates, days):
        return unfit
    closes = {
        ln.symbol: [(b.day, b.close * rates[ln.currency]) for b in saved[ln]]
        for ln in BALANCED_LINES
    }
    upto = _month_end(day)  #: each line priced at the close its shares are bought at, never later
    month = {ln.symbol: [p for d, p in closes[ln.symbol] if d <= upto] for ln in BALANCED_LINES}
    if lacking := [ln for ln in BALANCED_LINES if len(month[ln.symbol]) <= TRADING_DAYS_A_YEAR]:
        short = f"short of a year of bars, {none}"
        return [(ln, f"{_name(eve, ln)}: {ln.symbol} {short}") for ln in lacking]
    spent, others, zoo_spent, unknown = _others(root, at_work, rates)
    if unknown:
        why = f"the cost of {', '.join(unknown)} is not known, {none}"
        return [(ln, f"{_name(eve, ln)}: {why}") for ln in BALANCED_LINES]
    unused = max(ZOO_ROOM.capital - zoo_spent, Decimal(0))
    pool = max(settings.capital * (1 - KEPT_CASH) - others - unused, Decimal(0))
    left = max(pool - spent, Decimal(0))  #: the cash the four's own buys have not taken
    held = book.positions(root)
    four = {ln.symbol for ln in BALANCED_LINES}
    busy = {s for s in four if held.get(s, 0) > 0}
    busy |= {i.split("-")[2] for i in at_work if i.split("-")[2] in four}
    aim = weighed(pool, {s: _swing(s, closes[s], upto) for s in month})
    missing = {s: aim[s] for s in month if every or s not in busy}
    total = sum(missing.values(), Decimal(0))  #: the missing lines' aims together, scaled to left
    scale = min(Decimal(1), left / total) if total and not every else Decimal(1)
    pounds = {s: v * scale for s, v in missing.items()}
    return {
        s: (int(pounds[s] / month[s][-1]), pounds[s]) if s in pounds else (0, Decimal(0))
        for s in month
    }


def _after_fall(
    root: Path,
    priced: tuple[Line, Sequence[Bar], Decimal, tuple[int, Decimal]],
    day: date,
    settings: Settings,
) -> tuple[int, Decimal]:
    """THE MOST ONE BUY TAKES ITS LINE TO ONCE BUYING BEGAN AGAIN AFTER A BIG FALL (RB-1287): the
    half-size rule's share (restart_size) of its aim, in shares and in pounds, and never over the
    gate's room for the line at that share. With no fall, the aim as it is. Asked of buys alone: a
    month-end sale goes to the whole aim."""
    line, bars, fx, (aim, pounds) = priced
    if (back := standing(root, day).resumed) is None:
        return aim, pounds
    share = restart_size(
        days_since_restart=back.days_since_restart,
        worth=back.worth,
        restarted_at=back.restarted_at,
    )
    part = int(pounds * share / (_close(bars, day) * fx))  #: shares as the aim's: _aims
    return min(aim, part), min(pounds, room(line, settings)) * share


def _sized(
    root: Path,
    priced: tuple[Line, Sequence[Bar], Decimal, tuple[int, Decimal]],
    days: tuple[date, date],
    held: Mapping[str, int],
    settings: Settings,
) -> Order | book.Sent:
    """The line's buy at its last close and the day's rate, by the desk's one sizer held to its aim
    (Settings.shares) and to its pounds (full_pounds: the line's fifth and the open-risk cap never
    size or refuse it), both cut after a big fall (_after_fall), its close's age told (closed_age).
    Or its refusal: no cash left for it, every rule's (rule_refusal), the line sold by the desk
    this morning, or the sizer's."""
    (line, bars, fx, (aim, pounds)), (eve, day) = priced, days
    name = _name(eve, line)
    if aim < 1:
        return book.Sent(name, 0, f"{name}: no cash left for it, so it is not bought", Blocker.GATE)
    others = {s: n for s, n in held.items() if s != line.symbol}  #: a top-up is of a held line
    refused = rule_refusal(root, name, line, others, bars)
    if no := refused or sold_refusal(root, name, line.symbol, day, ("desk",)):
        return book.Sent(name, 0, *no)
    aim, pounds = _after_fall(root, priced, day, settings)
    if aim < 1:
        why = f"{name}: half size after a big fall buys no whole share of it"
        return book.Sent(name, 0, why, Blocker.GATE)
    decision, aimed = (
        Decision(BALANCED_WORD, line.symbol, eve, Action.BUY),
        replace(settings, shares=aim),
    )
    try:
        order = size(
            decision,
            line,
            bars[-1].close,
            fx,
            aimed,
            held,
            None,
            traded_value(bars, fx),
            full_pounds=pounds,
        )
        return replace(order, aged=closed_age(line, bars[-1].day, day))
    except Refused as gated:
        return book.Sent(name, 0, str(gated), Blocker.GATE)
