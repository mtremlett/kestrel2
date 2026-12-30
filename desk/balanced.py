"""balanced - THE PLAIN FOUR-ASSET HOLDING'S EQUAL-RISK SHARES (RB-1007, his yes of 27 Dec).
Each line weighs one over its yearly swing over the last 252 trading days, read only from the
closes up to the last month end; whole shares are then scaled so their risk at the stops, added
to the risk the book already holds, stays inside the desk's open-risk cap (equal_risk_shares,
data in, data out). Each line not held is then bought once, through the desk's one send (trade,
RB-1008)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import book, venues
from desk.book_parts2 import at_risk
from desk.broker import Broker, Disconnected
from desk.day_parts import _due, _watch, standing
from desk.day_send import _answer, _send, resting, resting_since, rule_refusal, sold_refusal
from desk.halt import Blocker
from desk.lines import TRADED, Line
from desk.orders import Order, Refused, Settings, size, stop_under, traded_value
from desk.risk import TRADING_DAYS_A_YEAR, Unrated, shares_for_risk, volatility
from desk.store import Bar
from desk.strategy import Action, Decision

BALANCED_WORD = "balanced"  #: each buy's id: the session decided on, this word and the line
#: his yes of 27 Dec: the four lines, bought in this order
BALANCED_LINES = tuple(
    next(ln for ln in TRADED if ln.symbol == s) for s in ("VUAG", "SGLN", "CMOD", "IDTL")
)
#: the switch: a file of this name in the desk's folder (RB-1009 reads it)
BALANCED_SWITCH = "BALANCED"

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


#: the shares aimed at, or each line not sized and why
Aims = dict[str, int] | list[tuple[Line, str]]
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
        aims = _aims(root, saved, rates, (day, eve), settings)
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


def _aims(
    root: Path,
    saved: Mapping[Line, Sequence[Bar]],
    rates: Mapping[str, Decimal],
    days: tuple[date, date],
    settings: Settings,
) -> Aims:
    """The shares aimed at of each of the four, the same however many are held: priced in pounds
    at the day's rate, each stop under its close, the risk held the desk's other lines' (at_risk).
    Else each line that cannot be sized, and why: one not due on the day (no bar of the session
    before), one without a rate, one short of bars, or a risk held that has no price."""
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
    upto = _month_end(day)  #: each stop under the close its shares are priced at, never a later one
    month = {ln: [p for d, p in closes[ln.symbol] if d <= upto] for ln in BALANCED_LINES}
    stops = {ln.symbol: stop_under(ln, c[-1]) for ln, c in month.items() if c}  #: none: short
    mine = book.own(root, book.positions(root), book.Side.DESK)
    others = {s: n for s, n in mine.items() if n and s not in {ln.symbol for ln in BALANCED_LINES}}
    one, price = BALANCED_LINES[0], Decimal(1)  #: at_risk reads a buy's side alone
    probe = Order(_name(eve, one), one, 1, price, price, stop_under(one, price), session=eve)
    risk = at_risk(root, others, probe, book.kind) or {}
    if blind := sorted(s for s, r in risk.items() if isinstance(r, Unrated)):
        why = f"the risk held on {', '.join(blind)} has no price, {none}"
        return [(ln, f"{_name(eve, ln)}: {why}") for ln in BALANCED_LINES]
    held = {s: r for s, r in risk.items() if not isinstance(r, Unrated)}
    sized = equal_risk_shares(closes, stops, held, settings.capital, settings.open_risk, on=day)
    short = f"short of a year of bars, {none}"
    return [
        (ln, f"{_name(eve, ln)}: {ln.symbol} {short}")
        for ln in BALANCED_LINES
        if ln.symbol in sized.short
    ] or dict(sized.shares)


def _sized(
    root: Path,
    priced: tuple[Line, Sequence[Bar], Decimal, int],
    days: tuple[date, date],
    held: Mapping[str, int],
    settings: Settings,
) -> Order | book.Sent:
    """The line's buy at its last close and the day's rate, by the desk's one sizer held to its
    aim (Settings.shares), or its refusal: no room under the open-risk cap, every rule's
    (rule_refusal), the line sold by the desk this morning, or the sizer's."""
    (line, bars, fx, aim), (eve, day) = priced, days
    name = _name(eve, line)
    if aim < 1:
        return book.Sent(name, 0, f"{name}: no room left under the open-risk cap", Blocker.GATE)
    refused = rule_refusal(root, name, line, held, bars)
    if no := refused or sold_refusal(root, name, line.symbol, day, ("desk",)):
        return book.Sent(name, 0, *no)
    decision, aimed = (
        Decision(BALANCED_WORD, line.symbol, eve, Action.BUY),
        replace(settings, shares=aim),
    )
    try:
        return size(decision, line, bars[-1].close, fx, aimed, held, None, traded_value(bars, fx))
    except Refused as gated:
        return book.Sent(name, 0, str(gated), Blocker.GATE)
