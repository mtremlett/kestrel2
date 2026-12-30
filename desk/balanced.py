"""balanced - THE PLAIN FOUR-ASSET HOLDING (RB-1007, his yes of 27 Dec; his 29 Dec: invested in
full, on paper, no borrowing). The pot's free cash is shared between the four, each line weighed
one over its yearly swing over the last 252 trading days, read only from the closes up to the last
month end (_aims). Each line not held is then bought once, through the desk's one send (trade,
RB-1008). equal_risk_shares is the older risk-capped sizing, kept for the replay (lab)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import book, venues
from desk.broker import Broker, Disconnected
from desk.day_parts import _due, _watch, standing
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
    Settings,
    size,
    traded_value,
)
from desk.risk import TRADING_DAYS_A_YEAR, shares_for_risk, volatility
from desk.store import Bar
from desk.strategy import Action, Decision

#: his yes of 27 Dec: the four lines, bought in this order
BALANCED_LINES = tuple(
    next(ln for ln in TRADED if ln.symbol == s) for s in ("VUAG", "SGLN", "CMOD", "IDTL")
)
#: the switch: a file of this name in the desk's folder (RB-1009 reads it)
BALANCED_SWITCH = "BALANCED"
KEPT_CASH = Decimal("0.02")  #: his 29 Dec: 2 in 100 of the pot kept as cash, never bought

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
    controls, the daily moves and the pounds the line traded. Each answer goes on the morning's
    list and into sent. A line short of bars, not due on the day or without a rate is named on the
    list under UNREAD, a link lost reading the buys still working under BROKER, and then none of
    the four is bought."""
    day, tell = told
    eve = [
        d
        for d in venues.sessions(BALANCED_LINES[0].venue, day - timedelta(days=14), day)
        if d < day
    ][-1]
    try:  #: a buy still working at the broker is held: never sent twice, nor past the lines cap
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
        if line.symbol in late or held.get(line.symbol):
            continue
        bars, fx = saved[line], rates[line.currency]
        made = book.intend(root, _name(eve, line), (BALANCED_WORD, line.symbol, eve), bars[-1])
        answer = _sized(root, (line, bars, fx, aims[line.symbol]), (eve, day), held, settings)
        if isinstance(answer, Order):
            pounds, moves = _watch(root, saved, rates, line.symbol)
            limits = (standing(root, day), pounds, moves, sent, traded_value(bars, fx))
            answer = _send(root, broker, answer, settings, tell, *limits)
        sent.append(_answer(root, day, answer))
        book.chain(root, made, answer)  #: signal, intent, answer: traced end to end (canon B5)


def _none(root: Path, days: tuple[date, date], sent: list[book.Sent], why: Sequence[_Why]) -> None:
    """None of the four is bought: each named on the morning's list and in sent, and why."""
    day, eve = days
    for line, said, kind in why:
        sent.append(_answer(root, day, book.Sent(_name(eve, line), 0, said, kind)))


def _name(eve: date, line: Line) -> str:
    return f"{eve:%Y%m%d}-{BALANCED_WORD}-{line.symbol}"


def _others(
    root: Path, at_work: Mapping[str, Decimal], rates: Mapping[str, Decimal]
) -> tuple[Decimal, Decimal, tuple[str, ...]]:
    """What the lines outside the four cost (his 29 Dec): the held ones at their newest buy's price
    and the day's rate, and the buys still working at the cost kept as sized (at_work), with the
    zoo's own share of the held. A line whose price or rate is not known is named, never counted
    as nothing: the caller refuses the four on it."""
    four = {ln.symbol for ln in BALANCED_LINES}
    held = {s: n for s, n in book.positions(root).items() if n > 0 and s not in four}
    paid = {f.symbol: f.price for f in book.fills(root) if f.quantity > 0}
    listed = {x.symbol: x.currency for x in TRADED}
    unknown = tuple(sorted(s for s in held if s not in paid or listed.get(s) not in rates))

    def pounds(shares: Mapping[str, int]) -> Decimal:
        return sum(
            (n * paid[s] * rates[listed[s]] for s, n in shares.items() if s not in unknown),
            Decimal(0),
        )

    working = sum((v for i, v in at_work.items() if i.split("-")[2] not in four), Decimal(0))
    zoo = book.own(root, held, book.Side.ZOO)
    return pounds(held) + working, pounds(zoo), unknown


def _aims(
    root: Path,
    saved: Mapping[Line, Sequence[Bar]],
    rates: Mapping[str, Decimal],
    days: tuple[date, date],
    settings: Settings,
    at_work: Mapping[str, Decimal],
) -> Aims:
    """The shares and pounds aimed at of each of the four (his 29 Dec): the pot's free cash, the
    capital less KEPT_CASH, less what the other lines cost held or working (_others), less the
    zoo's unused allowance (ZOO_ROOM less the zoo's own cost), shared one over each swing (weighed),
    each line's shares the whole ones its pounds buy at its month-end close. Else each line that
    cannot be sized, and why: one not due on the day (no bar of the session before), one without a
    rate, one short of bars, or a cost of another line that is not known."""
    (day, eve), none = days, "so none of the four is bought"
    unfit = [
        (ln, f"{_name(eve, ln)}: no bar of {eve}, {none}")
        for ln in BALANCED_LINES
        if not _due(ln, saved.get(ln, ()), day)
    ]
    unfit += [
        (ln, f"{_name(eve, ln)}: no rate in pounds for {ln.currency}, {none}")
        for ln in BALANCED_LINES
        if ln.currency not in rates
    ]
    if unfit:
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
    worth, zoo_worth, unknown = _others(root, at_work, rates)
    if unknown:
        why = f"the cost of {', '.join(unknown)} is not known, {none}"
        return [(ln, f"{_name(eve, ln)}: {why}") for ln in BALANCED_LINES]
    unused = max(ZOO_ROOM.capital - zoo_worth, Decimal(0))
    free = max(settings.capital * (1 - KEPT_CASH) - worth - unused, Decimal(0))
    swing = {s: _swing(s, closes[s], upto) for s in month}
    pounds = weighed(free, swing)
    return {
        s: (int(pounds[s] / month[s][-1]), pounds[s])  #: whole shares, never past the pounds
        for s in month
    }


def _sized(
    root: Path,
    priced: tuple[Line, Sequence[Bar], Decimal, tuple[int, Decimal]],
    days: tuple[date, date],
    held: Mapping[str, int],
    settings: Settings,
) -> Order | book.Sent:
    """The line's buy at its last close and the day's rate, by the desk's one sizer held to its aim
    (Settings.shares) and to its pounds (full_pounds: the line's fifth and the open-risk cap never
    size or refuse it), or its refusal: no cash left for it, every rule's (rule_refusal), the line
    sold by the desk this morning, or the sizer's."""
    (line, bars, fx, (aim, pounds)), (eve, day) = priced, days
    name = _name(eve, line)
    if aim < 1:
        return book.Sent(name, 0, f"{name}: no cash left for it, so it is not bought", Blocker.GATE)
    refused = rule_refusal(root, name, line, held, bars)
    if no := refused or sold_refusal(root, name, line.symbol, day, ("desk",)):
        return book.Sent(name, 0, *no)
    decision, aimed = (
        Decision(BALANCED_WORD, line.symbol, eve, Action.BUY),
        replace(settings, shares=aim),
    )
    try:
        return size(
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
    except Refused as gated:
        return book.Sent(name, 0, str(gated), Blocker.GATE)
