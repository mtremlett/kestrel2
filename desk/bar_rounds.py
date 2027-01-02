"""bar_rounds - THE INTRADAY ROUNDS (R-RUNNER-202) of the desk unattended: each intraday rule
at each whole bar of its span, through the same check, gate, stops and records as the day's
own; with the paper switch the zoo's rules too, one share each, said to be a MACHINERY TEST,
NOT EVIDENCE OF AN EDGE (CANON B6, his 22 Nov ruling); and the zoo's hour for his message."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path

from desk import bars as five_bars
from desk import book, day, day_parts, intraday, placing, restop, trend, venues, watch
from desk.halt import Blocker
from desk.lines import LINES, TRADED, Line
from desk.orders import (
    QUOTED,
    ZOO_DAY,
    Aged,
    Order,
    Refused,
    Sale,
    Settings,
    _stale,
    is_zoo,
    size,
    traded_value,
    zoo_level,
)
from desk.risk import Exposure, Restart
from desk.rollup import Candle
from desk.running_notes import (
    DAY,
    HOUR,
    MACHINERY,
    TROUBLE,
    VENUES,
    ZOO_NOTE,
    Desk,
    Rules,
    Saved,
    _note,
    notes,
)
from desk.store import Bar
from desk.strategy import Action, Decision

#: what the gate is given when the restart rule cannot be read: a record it always refuses
RULE_UNREAD = Restart(0, Decimal(0), Decimal(0), cause_written=False)


def _live(
    hot: Path, lines: Collection[Line], now: datetime
) -> tuple[dict[str, Decimal], dict[str, Aged]]:
    """Each line's live price (R-MONEY-74): the close of its latest five-minute bar of today's
    session in the fast store, so a gap-down open is sized and stopped by it; and how old
    each is at now, from the end of its bar (RB-789). A line the store never held, or with no
    bar yet today, has neither."""
    out, aged = dict[str, Decimal](), dict[str, Aged]()
    for line in lines:
        try:
            held = five_bars.five(hot, line, venues.hours(line.venue, now.date()).open, now)
        except LookupError:  # the store never held this line: no live price, never a guess
            continue
        if ended := [b for b in held if b.start + watch.BAR <= now]:  #: never one still forming
            out[line.symbol] = ended[-1].close
            aged[line.symbol] = now - (ended[-1].start + watch.BAR), watch.BAR
    return out, aged


@contextmanager
def stale_told(desk: Desk, now: datetime, placed: Sequence[book.Sent]) -> Iterator[None]:
    """A SALE THAT WENT ON A STALE PRICE IS TOLD (RB-888), whichever seller sent it: once the work
    within is over, or has failed, each sale it added to `placed` whose line's live price was more
    than two bars old at now is noted once a day in the gate's own words, the zoo's under its own
    name. A fault in the telling is itself told, and stops no order."""
    first = len(placed)
    try:
        yield
    finally:
        sales = [s.sale for s in placed[first:] if s.sale is not None]
        try:
            _tell_stale(desk, now, sales)
        except (sqlite3.Error, OSError, LookupError, ValueError) as fault:  #: the store's own
            ids = ", ".join(sale.order_id for sale in sales)
            words = f"How old the prices of these sales were could not be told: {ids}: {fault!r}."
            _note(desk.root, now, f"{TROUBLE} sale price ages {sales[0].order_id}", words)


def _tell_stale(desk: Desk, now: datetime, sales: Sequence[Sale]) -> None:
    """Note each sale whose live price was stale by the gate's own rule (orders._stale); a line
    with no live bar today has no age to tell."""
    aged = _live(desk.hot, {sale.line for sale in sales}, now)[1] if sales else {}
    for sale in sales:
        if words := _stale(sale, *aged.get(sale.line.symbol, (None, None))):
            front = f"{ZOO_NOTE} counts " * is_zoo(sale.order_id)
            what = f"{front}stale-sale {sale.order_id}"
            if not any((n.what, n.at.date()) == (what, now.date()) for n in notes(desk.root)):
                _note(desk.root, now, what, f"A sale went on an old price: {words}.")


def _latest(
    desk: Desk, lines: Mapping[str, Line], span: intraday.Span, now: datetime
) -> dict[str, list[Candle]]:
    """The venue's lines whose latest whole bar of the span just closed, with the session's bars."""
    length, bars = timedelta(minutes=span.value), dict[str, list[Candle]]()
    for symbol, line in lines.items():
        try:
            whole = intraday.session(desk.hot, line, span, now.date())
            made = [c for c in whole if c.start + length <= now]
        except LookupError:  # the store never held this span for the line: not decided on
            continue
        if made and made[-1].start + 2 * length > now:
            bars[symbol] = made
    return bars


def _trading(desk: Desk, venue: str, now: datetime) -> bool:
    """Whether the venue still trades by the desk's clock (a pretend day's: the step's moment),
    an early close included: a round that waited may have begun before the close."""
    at = desk.clock() if desk.clock else now
    hours = venues.open_at(venue, at)
    return hours is not None and at < hours.close


def _lines(name: str, venue: str) -> dict[str, Line]:
    """The venue's lines a rule decides on: those of its pool with a quoted spread."""
    return {ln.symbol: ln for ln in _pool(name) if ln.venue == venue and ln.symbol in QUOTED}


def _owed(desk: Desk, venue: str, at: datetime) -> list[Line]:
    """The venue's lines some rule decides on at a moment whose latest whole bar is not held; none
    before the session's first bar can have ended, or once the venue has closed."""
    hours, spans = venues.hours(venue, at.date()), dict[intraday.Span, dict[str, Line]]()
    for name, make in _rules(desk).items():
        spans.setdefault(make().span, {}).update(_lines(name, venue))
    owed: dict[Line, None] = {}
    for span, lines in spans.items():
        length = timedelta(minutes=span.value)
        if hours.open + length <= at < hours.close:
            held = _latest(desk, lines, span, at)
            owed.update((line, None) for symbol, line in lines.items() if symbol not in held)
    return list(owed)


def _freshened(desk: Desk, venue: str, now: datetime) -> datetime:
    """THE BAR IS ASKED FOR BEFORE IT IS DECIDED ON (RB-371: on 21 December the keeper and the step
    ran on clocks of their own, and the bar that had just ended was not yet asked for). The lines
    owed one are asked of the broker once, for every rule together; the moment the rules are judged
    at is given back. A line still without its bar is left out, its reason on the record."""
    if desk.fresh is None:
        return now
    at, told = desk.fresh(partial(_owed, desk, venue))
    if told:
        words = f"Not given: {'; '.join(told)}."
        _note(desk.root, now, f"{ZOO_NOTE} counts {venue} {now:%H%M} asked", words)
    return at


def _restop(
    desk: Desk,
    broker: placing.Paper,
    venue: str,
    now: datetime,
    fit: Mapping[Line, Sequence[Bar]],
    last: date,
    placed: list[book.Sent],
    tell: book.Tell,
) -> list[book.Sent]:
    """A round's pass over the held lines' stops (restop.move), its faults in `placed`. A stop not
    moved can leave a line under two, or under one for shares just sold: so the pass stays OWED,
    noted and told once, and the next step (rounds._again) checks the account, has the line left
    under one stop (running.recover) and makes the pass again, until none is left; then that too
    is noted. No order of the round is owed by it. A line's stop refused is told once a day, by
    its first refusal; the answers of the pass but those, handed back for the round's words."""
    first = len(placed)
    if book.killed(desk.root) is not None:
        return placed[first:]
    open_ = partial(_trading, desk, venue, now)  #: a third is sold only while the market trades
    restop.move(desk.root, broker, TRADED, fit, desk.room, placed, last, tell, venue, open_)
    restop.settle(desk.root, now, venue, placed, partial(_note, desk.root, now))
    answers = placed[first:]
    refused = [s for s in answers if s.order_id.endswith("-stop") and s.blocker is Blocker.BROKER]
    said = {n.what for n in notes(desk.root) if n.at.date() == now.date()} if refused else set()
    for s in refused:
        what = f"stop-refused {s.order_id}"
        if what not in said:
            _note(desk.root, now, what, f"A stop the broker refused: {s.reason}.")
    return [s for s in answers if s not in refused]


def _stops(
    desk: Desk, broker: placing.Paper, venue: str, now: datetime, placed: list[book.Sent]
) -> list[book.Sent]:
    """An intraday round's pass over its venue's stops, on the daily bars fit to decide on."""
    today = now.date()  #: the thirds by the venue's lines fit to decide on
    fit = _fit(desk.held(today), venue, today)[0]
    told = partial(_note, desk.root, now)  #: a disagreement at the broker, on the record
    return _restop(desk, broker, venue, now, fit, today, placed, told)


def stops_first(
    desk: Desk, broker: placing.Paper, live: Sequence[str], now: datetime, placed: list[book.Sent]
) -> None:
    """NO STOP WAITS ON A RULE'S BAR (RB-371): before any venue's round asks the broker for a bar,
    which can take seconds, every live venue's stops are moved and thirds sold. They read the
    daily bars alone, so none needs the bar asked for. Each answer is noted once a day."""
    if desk.fresh is None:
        return
    for venue in live:
        with stale_told(desk, now, placed):
            answers = _stops(desk, broker, venue, now, placed)
        said = {n.what for n in notes(desk.root) if n.at.date() == now.date()} if answers else set()
        for s in answers:
            if (what := f"stops-first {s.order_id}") not in said:
                words = f"{s.order_id}, {s.filled} shares done ({s.reason or 'sent'})."
                _note(desk.root, now, what, f"{VENUES[venue]}, a stop pass: {words}")


def _rules(desk: Desk) -> Rules:
    """The intraday rules a step trades: the desk's, and the zoo's behind its switch."""
    return {**desk.rules, **(intraday.ZOO_RULES if desk.zoo else {})}


def _pool(name: str) -> tuple[Line, ...]:
    """The lines a rule may trade: the zoo's for a zoo rule, the desk's for the rest."""
    return tuple(intraday.zoo_lines() if name in intraday.ZOO_RULES else LINES)


def _unquoted(desk: Desk, venue: str, now: datetime) -> None:
    """Name, once a day, each line of the venue an intraday rule leaves out for want of a quoted
    spread, so no intraday fill lands where the quoted pricing cannot price it."""
    left = sorted(
        {ln.symbol for n in _rules(desk) for ln in _pool(n) if ln.venue == venue} - set(QUOTED)
    )
    what = f"unquoted {venue}"
    if left and not any((n.what, n.at.date()) == (what, now.date()) for n in notes(desk.root)):
        _note(
            desk.root,
            now,
            what,
            f"{VENUES[venue]}, no intraday trade, no quoted spread: {', '.join(left)}.",
        )


def _intraday(
    desk: Desk, broker: placing.Paper, venue: str, now: datetime, placed: list[book.Sent]
) -> None:
    """THE INTRADAY ROUND (R-RUNNER-202): each rule decides on each line of the venue at its
    latest whole bar (a zoo rule, on the zoo's lines); its orders go by the one send path, each
    id dated with its bar's start, so a bar seen twice sends once. A buy is refused as the
    daily one is (day.refusal). The day's rates are kept first, so every fill can be priced.
    Stops are then moved; a round sending nothing is unkept. `placed` is the step's orders put to
    the broker, shared by its venues: capped at MAX_ORDERS."""
    book.record_rates(desk.root, now.date(), desk.rates(now.date()))
    _unquoted(desk, venue, now)
    at = _freshened(desk, venue, now)
    said: dict[bool, list[str]] = {False: [], True: []}  #: the desk's rules' words; the zoo's
    if not (open_ := _trading(desk, venue, now)):
        what = f"{ZOO_NOTE} counts {venue} {now:%H%M} shut"
        _note(desk.root, now, what, f"{VENUES[venue]} shut before this bar was judged: no order.")
    with stale_told(desk, at, placed):
        for name, make in _rules(desk).items() if open_ else ():
            machine = name in intraday.ZOO_RULES
            said[machine] += _rule_round(desk, broker, venue, now, name, make, placed, at)
        if said[False] or said[True]:
            answers = _stops(desk, broker, venue, now, placed)  #: for this round's own fills
            said[False] += [
                f"{s.order_id}, {s.filled} shares done ({s.reason or 'sent'})" for s in answers
            ]
    _bar_notes(desk.root, now, venue, said)


def _fit(
    saved: Saved, venue: str, today: date
) -> tuple[dict[Line, Sequence[Bar]], list[str], date]:
    """Of the bars saved before today, a venue's lines fit to decide on; the lines left out,
    by name (parked, or no bar of the session before today); and that session."""
    bars, parked = saved
    last = venues.sessions(venue, today - 9 * DAY, today)[-2]
    mine = {line: series for line, series in bars.items() if line.venue == venue}
    stale = {line for line, series in mine.items() if [bar.day for bar in series][-1:] != [last]}
    out = sorted(line.symbol for line in mine if line in stale or line.symbol in parked)
    return {line: series for line, series in mine.items() if line.symbol not in out}, out, last


def _counted(
    desk: Desk,
    venue: str,
    now: datetime,
    name: str,
    span: intraday.Span,
    lines: Mapping[str, Line],
    bars: Mapping[str, list[Candle]],
) -> None:
    """What a rule's pass judged, on the record: of the lines it was due, those left out for want
    of a fresh bar by name (kept under the zoo's name, so never sent at each bar). Due only once
    the session's first bar can have ended; a pass that judged none then is a fault, told once
    a day (TROUBLE)."""
    if not lines or now < venues.hours(venue, now.date()).open + timedelta(minutes=span.value):
        return
    left = sorted(set(lines) - set(bars))
    if left:
        words = f"{name}: due {len(lines)}, judged {len(bars)}, no fresh bar: {', '.join(left)}"
        _note(desk.root, now, f"{ZOO_NOTE} counts {venue} {now:%H%M} {name}", words + ".")
    if not bars:
        _note(
            desk.root,
            now,
            f"{TROUBLE} no fresh bar {venue}",
            f"{VENUES[venue]}, {name} judged none of its {len(lines)} lines at {now:%H:%M}.",
        )


def _sent(
    desk: Desk,
    broker: placing.Paper,
    now: datetime,
    d: intraday.IntradayDecision,
    order: Order | Sale,
    bar: Candle,
    placed: list[book.Sent],
) -> str:
    """One intraday order put to the broker by the one send path, its chain kept and its answer in
    words; none goes once its market has shut. One the broker has not seen counts in `placed`;
    past MAX_ORDERS it is carried to the next round. A buy meets the daily one's underlying and
    correlation caps (day._watch). After a big fall the desk's buy meets the restart rule
    (_back); one that cannot be read buys nothing, and a buy the broker has is still asked after.
    A sale, or the zoo's share, never asks that rule."""
    root, today, oid, venue = desk.root, now.date(), order.order_id, order.line.venue
    machine = d.strategy in intraday.ZOO_RULES
    if not _trading(desk, venue, now):
        return f"{oid}: not sent, {VENUES[venue]} shut before the order"
    new = broker.report(oid) is None
    stand = day.standing(root, today, machine, desk.room)
    caps: tuple[Exposure | None, Mapping[str, tuple[float, ...]] | None] = (None, None)
    again: Restart | str | None = None
    if isinstance(order, Order):  #: a buy's exposure and moves (Q4), the zoo's as the desk's
        caps = day._watch(root, desk.held(today)[0], desk.rates(today), d.symbol)
    if not machine and isinstance(order, Order):  #: the desk's buy alone waits on the restart
        again = _back(desk, today)
    made = book.intend(root, oid, (d.strategy, d.symbol, today), bar) if new else None
    traded = _traded(desk, today, order) if isinstance(order, Order) else None
    room = replace(ZOO_DAY, market_capital=desk.room.capital) if machine else desk.room
    unread = f"{oid}: no buy after a big fall, {again}" if isinstance(again, str) else None
    if new and unread:
        sent = book.Sent(oid, 0, unread, Blocker.GATE)
    else:
        stand = replace(stand, restart=RULE_UNREAD if isinstance(again, str) else again)
        sent = day._send(root, broker, order, room, None, stand, *caps, placed, traded)
        if unread and sent.blocker is Blocker.GATE:  #: its re-send (`-r1`), a new buy
            sent = replace(sent, reason=unread)
    if made is not None:
        book.chain(root, made, sent)
    placed += [sent] * (new or sent.sale is not None)  #: a sale sent again (`-r1`) is new
    tag = f" ({MACHINERY})" * machine
    return f"{sent.order_id}, {sent.filled} shares done ({sent.reason or 'sent'}){tag}"


def _back(desk: Desk, today: date) -> Restart | str | None:
    """What the restart rule reads before a desk rule's buy (day_parts.restart), as the daily buys
    ask it: on the bars saved before today, a parked line's left out."""
    saved, parked = desk.held(today)
    fit = {line.symbol: bars for line, bars in saved.items() if line.symbol not in parked}
    return day_parts.restart(desk.root, desk.room, today, fit)


def _rule_round(
    desk: Desk,
    broker: placing.Paper,
    venue: str,
    now: datetime,
    name: str,
    make: Callable[[], intraday.IntradayRule],
    placed: list[book.Sent],
    at: datetime | None = None,
) -> list[str]:
    """One rule's orders at the bar latest `at` a moment (default now), each said (_sent), the
    book read afresh. A zoo rule decides on the zoo's lines and buys one share on ZOO_DAY, its
    total within day._zoo_full's pounds. Every buy says how old its bar's close is."""
    root, today, said = desk.root, now.date(), list[str]()
    machine, held = name in intraday.ZOO_RULES, book.positions(desk.root)
    lines = _lines(name, venue)
    room = ZOO_DAY if machine else desk.room
    bars = _latest(desk, lines, make().span, at or now)
    _counted(desk, venue, now, name, make().span, lines, bars)
    side = book.Side.ZOO if machine else book.Side.DESK  #: each side's own holder (zoo-own-side)
    mine = {s: holder for s, (holder, _) in day._holders(root, side).items()}
    for d in intraday.today(venue, bars, mine, {name: make}):
        if d.action is Action.HOLD:
            continue
        oid = f"{today:%Y%m%d}-{name}-{d.symbol}-{d.at:%H%M}{d.action.name[0]}"
        order = _order(
            desk, room, d, lines[d.symbol], oid, bars[d.symbol][-1].close, held, bars[d.symbol]
        )
        if isinstance(order, Order):  #: how old its bar's close is, for the gate (zoo alike)
            length = timedelta(minutes=make().span.value)
            age = (at or now) - (bars[d.symbol][-1].start + length)
            order = replace(order, aged=(age, length))
            if machine:  #: tiny: one share, never the room
                order = replace(order, quantity=1)
                order = day._zoo_full(root, order, desk.rates(today)) or order
        if isinstance(order, str):
            said.append(order)
        else:
            said.append(_sent(desk, broker, now, d, order, bars[d.symbol][-1], placed))
    return said


def _bar_notes(root: Path, now: datetime, venue: str, said: Mapping[bool, list[str]]) -> None:
    """A bar's orders on the record: the desk's rules' under `intraday`, the zoo's under its own
    name (ZOO_NOTE), told in his hourly message, never at each bar."""
    for machine, words in said.items():
        if words:
            name = f"{ZOO_NOTE if machine else 'intraday'} {venue} {now:%H%M}"
            _note(root, now, name, f"{VENUES[venue]}, this bar's orders: {'; '.join(words)}.")


def zoo_hour(root: Path, now: datetime, down: bool = False) -> str:
    """The zoo's last hour for his hourly message, in one line (none: no words): its orders
    filled and those not, never a message of its own at each bar. With the Gateway down its
    orders are not sent, never 'not filled'."""
    if down:
        return f"\nZoo ({MACHINERY}): its orders are not sent while the Gateway is down."
    words = [
        n.words
        for n in notes(root)
        if n.what.split()[0] == ZOO_NOTE and "counts" not in n.what and now - n.at < HOUR
    ]
    if not words:
        return ""
    done = sum(w.count(" shares done") - w.count(", 0 shares done") for w in words)
    told = sum(w.count("; ") + 1 for w in words)
    return f"\nZoo ({MACHINERY}): {done} of {told} orders filled in the last hour."


def _traded(desk: Desk, today: date, order: Order) -> Decimal:
    """The pounds the order's line traded, by its saved daily bars; 0 when none are known."""
    saved = {line.symbol: bars for line, bars in desk.held(today)[0].items()}
    return traded_value(saved.get(order.line.symbol, ()), order.fx)


def _order(
    desk: Desk,
    room: Settings,
    d: intraday.IntradayDecision,
    line: Line,
    oid: str,
    close: Decimal,
    held: Mapping[str, int],
    candles: Sequence[Candle] = (),
) -> Order | Sale | str:
    """An intraday decision's order, under its bar's id; or, of a buy refused, why (the daily
    buy's refusals, its trend and market filters on the saved daily bars, and its line's
    currency with no rate in pounds today among them, before sizing). A zoo buy rests
    2 ATR(14) of the rule's own candles under the close, the 10% stop its floor. The desk's own
    is sized to half its room once buying began again after a big fall, as the daily one is."""
    today = d.at.date()
    if d.action is Action.SELL:
        return Sale(oid, line, book.side(desk.root, held, oid)[d.symbol], session=today)
    kept = desk.held(today)
    saved = {ln.symbol: bars for ln, bars in kept[0].items()}  #: the daily bars
    fit = {ln.symbol for ln in _fit(kept, line.venue, today)[0]}
    index = trend.INDEX[line.venue]  #: parked or stale, it is handed empty, as the daily round does
    market = {index: saved[index] if index in fit else ()}
    mine = book.side(desk.root, held, oid)  #: a zoo's 'held already' on its side, as _zoo_buy
    asked = mine if is_zoo(oid) else held
    if no := day.refusal(
        desk.root, oid, line, asked, saved.get(line.symbol, ()), {**saved, **market}
    ):
        return no[0]
    if (rate := desk.rates(today).get(line.currency)) is None:  #: as the daily round's Fault
        return f"{oid}: not sent, no rate in pounds for {line.currency} today"
    buy = Decision(d.strategy, d.symbol, today, d.action)
    level = zoo_level(line, close, candles) if is_zoo(oid) and candles else None
    stands = day.standing(desk.root, today, is_zoo(oid), desk.room)
    part = day_parts.part_of_room(stands.resumed)  #: the zoo's own is never asked: the whole
    try:
        return replace(
            size(buy, line, close, rate, room, mine, level=level, part=part),
            order_id=oid,
        )
    except Refused as refused:
        return str(refused)
