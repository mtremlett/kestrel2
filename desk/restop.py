"""restop - THE STOP IS SET FROM THE FILL (R-RUNNER-220). A buy is sized on the signal close
and leaves its stop there; once the fill is known the line's stop is moved to the level
under the fill's own price (orders.stop_under), so a gap down puts it under the fill and a
gap up keeps it 10% under its own. Every step looks again and moves a stop only once."""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import TypeVar

from desk import book, day_send, halt, placing
from desk.bars_form import PLACES
from desk.book_parts import keep
from desk.broker import Broker, Restopping
from desk.halt import Blocker
from desk.lines import Line
from desk.orders import Sale, Settings, atr, is_zoo, stop_under
from desk.store import Bar
from desk.store_parts import astray
from desk.strategy import STRATEGIES

T = TypeVar("T")
STOPS_FILE = "stops-owed.txt"  #: one line a change: the day, owed or done, the venue
STOPS_OWED, STOPS_DONE = "stops-owed {}", "stops-done {}"  #: a pass over the stops, by venue
STOP_LEFT = (
    "A held line's stop was not moved: {}. Until it is, the line may be under two stops or one at "
    "its old level; each step checks the account, leaves it under one and moves it again."
)
STOPS_CLEAR = "No stop's move is owed any more."
TRAIL_WINDOW, TRAIL_ATRS = 22, 3  #: the chandelier: the highest high since entry, 3 ATR(22) under
NOT_ASKED_MARK = "-unasked"  #: a stop left unasked by a silent broker is marked so in the levels
OWED_MARK = "-owed"  #: a stop whose move is owed is marked so in the levels
#: a share of the step's 900 s (paper.STEP_SECONDS) the stop pass may spend asking the broker
ASKING_SECONDS = 300.0
DESK_SIDE = 0  #: Broker.sides lists the desk's stops first, the zoo's second
#: STP-03: (close over the buy, share of the open gain the stop holds): half at 5% up, 3/4 at 10%
LOCKS = ((Decimal("1.05"), Decimal("0.5")), (Decimal("1.10"), Decimal("0.75")))
#: money-take-profit-thirds: a third of a desk buy sells at each of these many R over its buy price
THIRDS = (("tp1", 1), ("tp2", 2))
HOLDING_PART = "BAL"  #: the strategy part of the four-line holding's buys: kept whole as they rise
#: how moving one line's stop can fail: the link lost or the broker silent (OSError), no one stop
#: there to move (ValueError), the new stop refused, the old one's cancel refused (desk/placing.py)
STOP_FAULTS = (OSError, ValueError, placing.Unprotected, placing.NotCancelled)


@dataclass
class Lost:
    """The stops one pass over the lines did not move."""

    words: dict[str, str] = field(default_factory=dict)  #: by the stop's name, why
    silent: bool = False  #: the broker fell silent on one: no other is asked of in this pass
    unasked: set[str] = field(default_factory=set)  #: stop names left unasked by that silence
    clock: Callable[[], float] = time.monotonic
    until: float = float("inf")  #: when the pass's share of the step's time is spent
    selling: Callable[[], bool] = lambda: True  #: whether a third may be sold now (market open)


def trailed(line: Line, bars: Sequence[Bar], entry: date) -> Decimal | None:
    """THE ONE UNROUNDED TRAIL (money-trail-one-unrounded-sum): the highest daily high after the
    entry day less 3 x the desk's one ATR(22); None for a line short of the bars its ATR needs."""
    held = [b.high for b in bars if b.day > entry]
    if len(bars) <= TRAIL_WINDOW or not held:
        return None
    return max(held) - TRAIL_ATRS * atr(line, bars, TRAIL_WINDOW)


def chandelier(line: Line, bars: Sequence[Bar], entry: date) -> Decimal | None:
    """THE DESK STOP'S TRAIL (money-stop-ratchet): `trailed` floored onto the store's one price
    grid (bars_form.PLACES) as paper floors a moved stop onto its tick; None for a line short of
    bars, or whose trail is not under the last close (a stop there would sell the holding)."""
    whole = trailed(line, bars, entry)
    if whole is None:
        return None
    trail = whole.quantize(PLACES, ROUND_FLOOR)
    return trail if trail < bars[-1].close else None


def locked(at: Decimal, close: Decimal) -> Decimal | None:
    """STP-03 (money-stop-locks-the-gain): the level that holds half the open gain once the close
    stands 5% over the buy price, three quarters at 10%, floored onto the store's price grid; None
    below 5%. Always under the close, so a stop there never sells the holding at once."""
    share = (
        LOCKS[1][1]
        if close >= at * LOCKS[1][0]
        else LOCKS[0][1]
        if close >= at * LOCKS[0][0]
        else None
    )
    return None if share is None else (at + share * (close - at)).quantize(PLACES, ROUND_FLOOR)


def _trail(line: Line, seen: Sequence[Bar], entered: date, at: Decimal) -> Decimal | None:
    """The higher of the chandelier and the gain's lock, or None when neither is due."""
    levels = [
        chandelier(line, seen, entered),
        locked(at, seen[-1].close) if seen and seen[-1].day > entered else None,
    ]
    return max((x for x in levels if x is not None), default=None)


def _five(order_id: str) -> bool:
    """Whether the buy's order names one of the five frozen strategies: it keeps every share and
    its first stop as it rises, and leaves by its own rule's sell or that stop (his 22 Dec)."""
    return order_id.split("-")[1:2] != [] and order_id.split("-")[1] in STRATEGIES


def _level(name: str, line: Line, fill: Decimal, kept: Decimal | None) -> Decimal:
    """The level a buy's stop is due: 10% under its fill, or, for a zoo buy, the tighter level its
    rule kept that is still under the fill: a zoo rule's stop is never loosened to the floor."""
    level = stop_under(line, fill)
    return kept if is_zoo(name) and kept is not None and level < kept < fill else level


def _target(
    name: str, was: Decimal | None, level: Decimal, trail: Decimal | None, fresh: bool, raised: bool
) -> Decimal | None:
    """The level a stop is to move to, or None. A desk buy's stop ratchets: it moves up to the
    trail when that is higher than the stop resting, never down; only a buy newer than the bars
    (its fill's own step) may still be set down to the level under its fill. A stop once raised
    to the trail (`raised`) is never lowered, with or without bars to judge it by."""
    if is_zoo(name) or trail is None:
        return None if was == level or (raised and was is not None and level < was) else level
    level = max(level, trail)
    if raised:
        return level if was is not None and level > was else None
    return level if was is None or (level > was or (fresh and level != was)) else None


def _newest(root: Path) -> dict[str, tuple[str, int, Decimal, date]]:
    """Each held line's newest buy of each side holding it (book.own: the desk's and the zoo's
    apart, zoo-own-side), by its order id: the line, its shares, the mean price paid, the day in."""
    paid: dict[str, dict[str, list[tuple[int, Decimal]]]] = {}
    entered: dict[str, date] = {}
    for fill in book.fills(root):
        if fill.quantity > 0:
            paid.setdefault(fill.symbol, {}).setdefault(fill.order_id, []).append(
                (fill.quantity, fill.price)
            )
            entered.setdefault(fill.order_id, fill.day)
    newest: dict[str, tuple[str, int, Decimal, date]] = {}
    held = book.positions(root)
    for side in book.Side:
        for symbol in book.own(root, held, side):  #: a side's own shares come of its own buys
            order_id, fills = [b for b in paid[symbol].items() if book.side_of(b[0]) is side][-1]
            shares = sum(quantity for quantity, _ in fills)
            at = sum((q * p for q, p in fills), Decimal(0)) / shares
            newest[order_id] = symbol, shares, at, entered[order_id]
    return newest


def _due(
    kept: dict[str, Decimal],
    named: Mapping[str, Line],
    bars: Mapping[Line, Sequence[Bar]],
    held: Mapping[str, tuple[str, int, Decimal, date]],
) -> dict[str, tuple[str, str, Decimal, bool]]:
    """Each newest buy's line, its stop, the level it is due if it is to move, and whether
    that level is the trail (a stop raised to it is marked `<id>-trail`, never lowered)."""
    due: dict[str, tuple[str, str, Decimal, bool]] = {}
    for order_id, (symbol, _, at, entered) in held.items():
        was = kept.get(name := f"{order_id}-stop")
        line = named[symbol]
        seen = bars.get(line, ())
        trail = None if _five(order_id) else _trail(line, seen, entered, at)
        fresh = not seen or entered >= seen[-1].day
        under = _level(name, line, at, was)
        if (
            level := _target(name, was, under, trail, fresh, f"{order_id}-trail" in kept)
        ) is not None:
            due[order_id] = (
                symbol,
                name,
                level,
                trail is not None and level == trail and level > under,
            )
    return due


def _sound(
    root: Path,
    kept: Mapping[str, Decimal],
    held: Mapping[str, tuple[str, int, Decimal, date]],
    named: Mapping[str, Line],
    bars: Mapping[Line, Sequence[Bar]],
    round_: list[book.Sent] | None,
    day: date | None,
) -> dict[str, tuple[str, int, Decimal, date]]:
    """The buys whose price is in the line's unit. One far out of it (store_parts.astray) from
    the last close, or on a pass with no bars for the line from the stop it was sent with,
    sets no stop, trail or sale: the stop stays, and the line is named on the round's answers,
    or else on the day's list."""
    odd: dict[str, tuple[str, Blocker]] = {}
    sound = dict(held)
    for order_id, (symbol, _, at, _) in held.items():
        seen = bars.get(named[symbol])
        near = seen[-1].close if seen else kept.get(f"{order_id}-stop")
        if near is not None and astray(Bar(held[order_id][3], at, at, at, at, 0), near):
            words = f"{symbol}: bought at {at}, its price near {near}: a unit fault"
            odd[f"{order_id}-stop"] = words, Blocker.UNREAD
            del sound[order_id]
    if round_ is None and day is not None:
        halt.note(root, day, (halt.Blocked(o, b, 0, words) for o, (words, b) in odd.items()))
    else:
        _named(round_, odd)
    return sound


def _split_held(
    root: Path,
    broker: Restopping,
    kept: dict[str, Decimal],
    held: Mapping[str, tuple[str, int, Decimal, date]],
    named: Mapping[str, Line],
    bars: Mapping[Line, Sequence[Bar]],
    lost: Lost,
) -> dict[str, tuple[str, int, Decimal, date]]:
    """money-split-moves-the-stop: each named line's buy, shares and price as a split since entry (a
    line's `splits`, up to its last bar; the ratio multiplies old prices) leaves them, and its
    resting stop moved by the same ratio once (`<id>-split` keeps the ratio applied), no sale."""
    now: dict[str, tuple[str, int, Decimal, date]] = {}
    for order_id, (symbol, shares, at, entered) in held.items():
        if symbol not in named:
            continue
        seen, name = bars.get(line := named[symbol], ()), f"{order_id}-stop"
        ratio = Decimal(1)
        for when, one in line.splits:
            ratio *= one if seen and entered < when <= seen[-1].day else 1
        now[order_id] = (
            symbol,
            int((shares / ratio).to_integral_value(ROUND_HALF_UP)),
            at * ratio,
            entered,
        )
        done = kept.get(f"{order_id}-split", Decimal(1))
        if ratio == done or name not in kept:
            continue
        level = (kept[name] * ratio / done).quantize(PLACES, ROUND_FLOOR)
        sides = _sides(broker, {name: (symbol, level)}, lost)
        if sides and symbol in sides[is_zoo(name)] and _moved(broker, symbol, name, level, lost):
            kept[name], kept[f"{order_id}-split"] = level, ratio
            keep(root / book.STOPS, [book.LEVELS, *kept.items()])
    return now


def _sold(root: Path) -> dict[str, int]:
    """The shares each sale id has sold; a sale sent again as `<id>-r1` (pattern 25), for what
    a part fill left as `<id>-p<sold>`, or dated `<id>-d<session>` counts as its own id's."""
    sold: dict[str, int] = {}
    for fill in book.fills(root):
        if fill.quantity < 0:
            base = re.sub(r"(-r1|-p\d+|-d\d{8})+$", "", fill.order_id)
            sold[base] = sold.get(base, 0) - fill.quantity
    return sold


def _risks(
    root: Path, kept: dict[str, Decimal], held: Mapping[str, tuple[str, int, Decimal, date]]
) -> None:
    """Keep each desk buy's R once, before its stop first moves: its buy price less the first stop
    the desk rested for it (`<id>-risk`, in the book's levels: the one home of the first stop)."""
    new = {
        f"{order_id}-risk": at - first
        for order_id, (_, _, at, _) in held.items()
        if book.kind(order_id) == "desk"
        and f"{order_id}-risk" not in kept
        and f"{order_id}-trail" not in kept  #: its stop has moved: no longer the first one rested
        and (first := kept.get(f"{order_id}-stop")) is not None
        and first < at
    }
    if new:
        kept.update(new)
        keep(root / book.STOPS, [book.LEVELS, *kept.items()])


def _ask(
    lost: Lost,
    named: Mapping[str, str],
    call: Callable[[], T],
    faults: tuple[type[BaseException], ...] = STOP_FAULTS,
    left: bool = False,
) -> tuple[T] | None:
    """THE ONE DOOR to the broker for the stop pass (pattern 28): its answer in a tuple, or None,
    each of `named` (id: words' start) then in `lost` with the broker's words, that line's fault
    alone. A silent broker (TimeoutError) is asked no more: the rest are `unasked` stops, the
    faulting call's too when `left` (it asked a list, not the stop)."""
    why: BaseException | None = None
    lost.silent = lost.silent or lost.clock() >= lost.until  #: the time spent reads as silence
    if not lost.silent:
        try:
            return (call(),)
        except faults as fault:
            why = fault
            lost.silent = isinstance(fault, TimeoutError)
    for name, start in named.items():
        lost.words[name] = f"{start}: " + (
            "not asked, the broker silent" if why is None else f"{why!r}"
        )
        if lost.silent and (why is None or left) and name.endswith("-stop"):
            lost.unasked.add(name)
    return None


def _moved(broker: Restopping, symbol: str, name: str, level: Decimal, lost: Lost) -> bool:
    """Whether the broker moved one line's stop to level, on its buy's own side (_ask)."""
    start = {name: f"{symbol}: its stop not moved to {level}"}
    return (
        _ask(lost, start, lambda: broker.restop(symbol, level, *(True,) * is_zoo(name))) is not None
    )


def _sides(
    broker: Restopping, stops: Mapping[str, tuple[str, Decimal]], lost: Lost
) -> list[dict[str, Decimal | int]] | None:
    """The broker's resting stops, desk's first; None: each of `stops` stays owed."""
    start = {n: f"{s}: its stop not moved to {v}: its list of stops" for n, (s, v) in stops.items()}
    got = _ask(lost, start, lambda: [dict(side) for side in broker.sides()], left=True)
    return None if got is None else got[0]


def _breakeven(
    root: Path,
    broker: Restopping,
    kept: dict[str, Decimal],
    symbol: str,
    order_id: str,
    at: Decimal,
    third: int,
    lost: Lost,
) -> None:
    """Once a buy's first third is sold, its desk-side stop is raised to the buy price and marked
    `<id>-trail`, so it is never lowered; one the broker did not move is put in `lost` (_moved)."""
    name = f"{order_id}-stop"
    if not (third and _sold(root).get(f"{order_id}-tp1", 0) >= third and kept.get(name, at) < at):
        return
    sides = _sides(broker, {name: (symbol, at)}, lost)
    if sides and symbol in sides[DESK_SIDE] and _moved(broker, symbol, name, at, lost):
        kept[name] = kept[f"{order_id}-trail"] = at
        keep(root / book.STOPS, [book.LEVELS, *kept.items()])


def _unasked(broker: Broker, sale_id: str, sending: str, symbol: str, lost: Lost) -> bool | None:
    """Whether the broker had not seen a sale's id; None when it could not be asked (_ask)."""
    got = _ask(lost, {sale_id: f"{symbol}: {sale_id}"}, lambda: broker.report(sending), (OSError,))
    return None if got is None else got[0] is None


def _thirds(
    root: Path,
    broker: Restopping,
    buy: tuple[str, str, int, Decimal, Decimal],
    line: Line,
    now: tuple[Decimal, date],
    send: tuple[Settings, list[book.Sent], book.Tell | None],
    lost: Lost,
) -> bool:
    """Sell a buy's thirds that are due (its id, line's symbol, a third, price paid and R in `buy`;
    the last close and the session in `now`); False when the broker could not be asked, which
    names the line (_unasked) and leaves its stop for the next pass."""
    (order_id, symbol, third, at, risk), (close, day), (settings, round_, tell) = buy, now, send
    for suffix, times in THIRDS:
        sale_id = f"{order_id}-{suffix}"
        done = _sold(root).get(sale_id, 0)
        if done >= third or close < at + times * risk or third == 0 or not lost.selling():
            continue
        #: dated, so a sale the broker answered with no fill is sent again the next session
        sending = f"{sale_id}-d{day:%Y%m%d}" + (f"-p{done}" if done else "")
        if (new := _unasked(broker, sale_id, sending, symbol, lost)) is None:
            return False
        sale = Sale(sending, line, third - done, day)
        sent = day_send._send(root, broker, sale, settings, tell, None, round_=round_)
        round_ += [sent] * (new or sent.order_id != sending)  #: a re-send (`-r1`) is new
        if sent.filled < third - done:
            break
    return True


def _profits(
    root: Path,
    broker: Restopping,
    held: Mapping[str, tuple[str, int, Decimal, date]],
    named: Mapping[str, Line],
    bars: Mapping[Line, Sequence[Bar]],
    settings: Settings,
    round_: list[book.Sent],
    day: date,
    tell: book.Tell | None,
    lost: Lost,
) -> None:
    """money-take-profit-thirds: a desk buy sells a third at +1R and another at +2R over its buy
    price (R: the buy price less the first stop the desk rested, kept as `<id>-risk` the first
    time the buy is seen), each sale once by its id; once the first third is sold the rest's stop
    is raised to the buy price, marked `<id>-trail` so it is never lowered. Each sale is judged by
    the closes up to the session `day` it is dated (the round's decision session) and goes by the
    day's one send (day_send._send) with the round's `tell`, its answer added to the round's
    (`round_`, its one cap) only when the broker had not seen its id, so a sale answered once is
    never counted again; a third not sold whole is said there and tried again next session; no
    other line waits for it."""
    kept = book.levels(root)
    for order_id, (symbol, shares, at, entered) in held.items():
        closed = [bar for bar in bars.get(named[symbol], ()) if bar.day <= day]
        if book.kind(order_id) != "desk" or not closed or closed[-1].day < entered:
            continue
        if order_id.split("-")[1:2] == [HOLDING_PART] or _five(order_id):
            continue
        if (risk := kept.get(f"{order_id}-risk")) is None:
            words = f"{order_id}-tp1: no first stop to measure R by: no profit taken"
            round_.append(book.Sent(f"{order_id}-tp1", 0, words, Blocker.GATE))
            continue
        third = shares // 3
        buy = (order_id, symbol, third, at, risk)
        if _thirds(
            root,
            broker,
            buy,
            named[symbol],
            (closed[-1].close, day),
            (settings, round_, tell),
            lost,
        ):
            _breakeven(root, broker, kept, symbol, order_id, at, third, lost)


def _rest(
    root: Path,
    broker: Restopping,
    kept: dict[str, Decimal],
    due: Mapping[str, tuple[str, str, Decimal, bool]],
    lost: Lost,
) -> dict[str, Decimal]:
    """Each due stop rested at its level on its buy's own side (never the other's) and kept, one
    raised to the trail marked so; the lines moved, by symbol, with the new level. A stop the
    broker did not move keeps no level (it is due again next step) and is put in `lost` (_moved)."""
    stops = {name: (symbol, level) for symbol, name, level, _ in due.values()}
    sides = _sides(broker, stops, lost) if due else []  #: asked only when due
    moved: dict[str, Decimal] = {}
    if sides is None:
        _owe(root, kept, due, lost)
        return moved
    #: a stop left unasked by a silent broker goes first, the longest left first (stable sort)
    first = sorted(due.values(), key=lambda d: -kept.get(d[1].replace("-stop", NOT_ASKED_MARK), 0))
    for symbol, name, level, trailed in first:
        if symbol in sides[is_zoo(name)] and _moved(broker, symbol, name, level, lost):
            kept[name] = level
            if trailed:
                kept[name.replace("-stop", "-trail")] = level
            keep(root / book.STOPS, [book.LEVELS, *kept.items()])
            moved[symbol] = level
    _owe(root, kept, due, lost)
    return moved


def _owe(
    root: Path,
    kept: dict[str, Decimal],
    due: Mapping[str, tuple[str, str, Decimal, bool]],
    lost: Lost,
) -> None:
    """Keep a marker (`<id>-unasked`) for each stop a silent broker left unasked this pass, the
    count of passes it has been left, and drop it from each due stop that was asked, so the next
    step asks the unasked first, the longest left first."""
    marks = {
        (mark := name.replace("-stop", NOT_ASKED_MARK)): kept.get(mark, Decimal(0)) + 1
        for name in lost.unasked
    }
    asked = {name.replace("-stop", NOT_ASKED_MARK) for _, name, _, _ in due.values()} - marks.keys()
    if marks != {k: kept.get(k) for k in marks} or asked & kept.keys():
        for gone in asked:
            kept.pop(gone, None)
        kept.update(marks)
        keep(root / book.STOPS, [book.LEVELS, *kept.items()])


def _parked(
    named: Mapping[str, Line], bars: Mapping[Line, Sequence[Bar]], venue: str | None
) -> tuple[set[str], set[str]]:
    """The symbols of the pass's `venue`, and those of them with no fit bars this pass: another
    venue's lines are that venue's pass to say, and its marks stay as they are."""
    mine = {symbol for symbol, line in named.items() if line.venue == venue}
    return mine, {symbol for symbol in mine if not bars.get(named[symbol])}


def _owing(
    root: Path,
    kept: dict[str, Decimal],
    held: Mapping[str, tuple[str, int, Decimal, date]],
    venue: tuple[set[str], set[str]],
    lost: Lost,
) -> None:
    """A stop not moved is marked owed (`<id>-owed`, in the levels) until it is moved or its
    position closed. One owed whose line has no fit prices this pass (`venue`'s second set, parked:
    nothing can be found due) stays in `lost`, so the record still names it; a line of the venue
    with prices and no move due is clear; a line of another venue keeps its mark."""
    before = {k for k in kept if k.endswith(OWED_MARK)}
    marks: set[str] = set()
    mine, parked = venue
    for order_id, (symbol, _, _, _) in held.items():
        name, mark = f"{order_id}-stop", f"{order_id}{OWED_MARK}"
        if name in lost.words or (mark in before and symbol not in mine):
            marks.add(mark)
        elif mark in before and symbol in parked:
            lost.words[name] = f"{symbol}: its stop's move is still owed: its prices are parked"
            marks.add(mark)
    if marks != before:
        for gone in before - marks:
            del kept[gone]
        kept.update(dict.fromkeys(marks, Decimal(0)))
        keep(root / book.STOPS, [book.LEVELS, *kept.items()])


def move(
    root: Path,
    broker: Restopping,
    lines: Iterable[Line],
    bars: Mapping[Line, Sequence[Bar]] | None = None,
    settings: Settings | None = None,
    round_: list[book.Sent] | None = None,
    day: date | None = None,
    tell: book.Tell | None = None,
    venue: str | None = None,
    selling: Callable[[], bool] = lambda: True,
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, Decimal]:
    """Move each held line's resting stop to the level its newest buy's fill is due, and keep
    the level as the desk's own (book.levels) once the broker has it; the lines moved, by
    symbol, with the new level. A level already kept is not sent again, so a step run twice
    moves nothing. The stop moved is the side's of the buy (zoo or desk). A held line not in
    `lines` is one fault on the round's answers (_unlisted); a line whose side rests no stop of
    its own (IDTL, 4 Dec: the other side's guarded it) is left to the day's list (day._bare);
    either way every other line still moves. A desk buy outside the five (_five) also ratchets
    its stop to the chandelier of the `bars` given (never lower than the stop resting). Given the
    `settings` too (and the round's answers, `round_`, to add each sale's to), it also takes its
    profit in thirds (_profits) while `selling`, its sales dated the session `day` decided on, a
    disagreement at the broker told by `tell`. R is kept before a stop rises to the trail, so a
    buy held before its R was first kept still has its first stop to measure R by.
    A `venue` stop with no fit bars stays owed (_owing). Killed: nothing sent. ASKING_SECONDS."""
    if book.killed(root) is not None:
        return {}
    kept = book.levels(root)
    named, newest = {line.symbol: line for line in lines}, _newest(root)
    lost = Lost(clock=clock, until=clock() + ASKING_SECONDS, selling=selling)
    held = _split_held(root, broker, kept, newest, named, bars or {}, lost)
    held = _sound(root, kept, held, named, bars or {}, round_, day)
    due = _due(kept, named, bars or {}, held)
    if settings is not None:  #: a held buy's R, before its stop rises to the trail
        _risks(root, kept, {o: h for o, h in held.items() if o not in due or due[o][3]})
    moved = _rest(root, broker, kept, due, lost)
    if settings is not None:
        #: after the fill's own stop is rested: R is its first stop's (a stop not moved has none)
        _risks(root, kept, {o: h for o, h in held.items() if f"{o}-stop" not in lost.words})
    if settings is not None and bars:
        if round_ is None or day is None:
            raise ValueError("restop.move: settings given, so the round's answers and the day too")
        _profits(root, broker, held, named, bars, settings, round_, day, tell, lost)
    _unlisted(round_, {buy[0]: o for o, buy in newest.items() if buy[0] not in named})
    _owing(root, kept, held, _parked(named, bars or {}, venue), lost)
    #: a sale not asked is carried to the next session, no order of the round's (day_send._asked)
    kind = {n: Blocker.BROKER if n.endswith("-stop") else Blocker.CARRIED for n in lost.words}
    _named(round_, {name: (words, kind[name]) for name, words in lost.words.items()})
    return moved


def stops_owed(root: Path, now: datetime, venue: str) -> bool:
    """Whether the venue's newest pass over the stops today left one not moved (settle)."""
    path, owed = root / STOPS_FILE, False
    if path.exists():
        with path.open(encoding="utf-8") as kept:
            for line in kept:
                when, state, where = line.split()
                if when == now.date().isoformat() and where == venue:
                    owed = state == "owed"
    return owed


def settle(
    root: Path,
    now: datetime,
    venue: str,
    placed: Sequence[book.Sent],
    say: Callable[[str, str], None],
) -> None:
    """The pass over the stops stays OWED while a stop of `placed` was not moved (a broker
    fault), kept here and said once through `say(what, words)`; the next step makes the pass
    again, until none is left, and then that too is kept and said. The one home of the record:
    the rounds only ask `stops_owed`."""
    faults = [
        f"{s.reason}"
        for s in placed
        if s.order_id.endswith("-stop") and s.blocker is Blocker.BROKER
    ]
    if bool(faults) is not stops_owed(root, now, venue):
        with (root / STOPS_FILE).open("a", encoding="utf-8") as out:
            out.write(f"{now.date().isoformat()} {'owed' if faults else 'done'} {venue}\n")
        state = (STOPS_OWED if faults else STOPS_DONE).format(venue)
        say(state, STOP_LEFT.format("; ".join(faults)) if faults else STOPS_CLEAR)


def _unlisted(round_: list[book.Sent] | None, unlisted: Mapping[str, str]) -> None:
    """A held line the list no longer names (pattern 20): one fault on the round's answers, by its
    newest buy's stop, named once however often the step runs; its stop is left where the broker
    holds it. With no round to name it in, it is said by name (the other stops already moved)."""
    _named(
        round_,
        {
            f"{order_id}-stop": (
                f"{symbol}: held but no longer in LINES: its stop left where the broker holds it",
                Blocker.UNREAD,
            )
            for symbol, order_id in unlisted.items()
        },
    )


def _named(round_: list[book.Sent] | None, faults: Mapping[str, tuple[str, Blocker]]) -> None:
    """Each fault, by its stop's id, once on the round's answers; with no round to name it in,
    raised by its words (every other stop has moved already)."""
    for order_id, (words, blocker) in faults.items():
        if round_ is None:
            raise ValueError(f"restop.move: {words}, and no round's answers to name it in")
        if all(sent.order_id != order_id for sent in round_):
            round_.append(book.Sent(order_id, 0, words, blocker))
