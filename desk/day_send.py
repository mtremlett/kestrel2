"""day_send - THE DAY'S ONE SEND: an order's answer on the morning's list, a buy's refusals
before sizing, the round's one cap, the lines one side sold today and each line's last buyer.
desk.day, its zoo round and the intraday rounds send through these."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from itertools import pairwise
from pathlib import Path

from desk import book, halt, handpark, paper, placing, risk, trend
from desk.book import _working as _working
from desk.book_parts import retry_id
from desk.broker import Broker, Report
from desk.halt import Blocker, Stopped
from desk.lines import Line
from desk.orders import Order, Refused, Sale, Settings, strategy_of
from desk.risk import Exposure, Standing
from desk.store import Bar

PARKER = "desk"  #: the parker's name on the desk's own parking
WRONG_UNIT_TIMES = 50  #: a newest close this many times from the one before: a wrong unit


def resting(root: Path, broker: Broker, day: date) -> dict[str, int]:
    """Each line with a desk buy sent, unfilled and still working at the broker (book.working), at
    no shares: the gate counts it among the lines held (orders.gate), however late it fills."""
    filled = {f.order_id for f in book.fills(root)}
    left = (i for i in book.working(root, broker, day) if i not in filled)
    return {i.split("-")[2]: 0 for i in left if book.side_of(i) is book.Side.DESK}


def resting_since(round_: Sequence[book.Sent]) -> dict[str, int]:
    """The lines the round's own desk answers left working at the broker, at no shares."""
    left = (a.order_id for a in round_ if not a.filled and _working(a.reason or ""))
    return {i.split("-")[2]: 0 for i in left if book.side_of(i) is book.Side.DESK}


def _holders(root: Path, side: book.Side) -> dict[str, tuple[str, date]]:
    """Each line one side holds (book.side, its own shares), by that side's last buy of it: the
    rule holding it and the day it was bought, apart from any other side's holding of the line
    (zoo-own-side); a stranger's buy holds for none."""
    held = book.own(root, book.positions(root), side)
    buys = {
        f.symbol: f for f in book.fills(root) if f.quantity > 0 and book.side_of(f.order_id) is side
    }
    return {
        s: (strategy_of(f.order_id), f.day)
        for s, f in buys.items()
        if s in held and strategy_of(f.order_id) != "stranger"
    }


def _answer(root: Path, day: date, sent: book.Sent) -> book.Sent:
    """An order's answer, put on the morning's list if it was blocked and taken off if not."""
    if sent.blocker is None or sent.reason is None:
        halt.note(root, day, (), (sent.order_id,))
    else:
        blocked = halt.Blocked(sent.order_id, sent.blocker, sent.filled, sent.reason)
        halt.note(root, day, (blocked,))
    return sent


def refusal(
    root: Path,
    name: str,
    line: Line,
    held: Mapping[str, int],
    bars: Sequence[Bar],
    by_symbol: Mapping[str, Sequence[Bar]],
) -> tuple[str, Blocker] | None:
    """THE ONE HOME of a buy's refusals before sizing, daily or intraday (R-RUNNER-436): the
    refusals of every rule (rule_refusal), then his 26 Nov trend and market filters
    (trend.refusal) on the line's bars (by_symbol: bars by symbol), kept for the zoo, the
    incubation and the rounds; each said with its blocker. None: the buy may be sized."""
    return rule_refusal(root, name, line, held, bars) or trend.refusal(name, line, bars, by_symbol)


def rule_refusal(
    root: Path, name: str, line: Line, held: Mapping[str, int], bars: Sequence[Bar]
) -> tuple[str, Blocker] | None:
    """A buy's refusals with no trend or market filter, as the five daily strategies are run (his
    18 Dec: "The index filter is the desk's own addition too"; a rule whose published text names
    a 200-day filter, Connors' RSI-2, applies it in its own signal): a line no ISA can hold
    (line.isa no) or no retail customer may buy (line.retail no), one parked by hand, one held
    already, or one whose newest close is WRONG_UNIT_TIMES times or more from the one before
    (pence read as pounds); each said with its blocker. None: the buy may be sized."""
    if line.isa is False or line.retail is False:
        why = (
            "is recorded as a line no stocks and shares ISA can hold"
            if line.isa is False
            else "is recorded as a line no UK retail customer may buy"
        )
        return f"{name}: not sent, {line.symbol} {why}", Blocker.GATE
    if hand := handpark.parked(root).get(line.symbol):
        return f"{name}: not sent, parked by hand: {line.symbol} ({hand})", Blocker.GATE
    if held.get(line.symbol):
        return f"{name}: not sent, {line.symbol} is held already", Blocker.HELD
    last = [bar.close for bar in bars[-2:]]
    if last and max(last) >= WRONG_UNIT_TIMES * min(last):
        why = f"its newest price is {last[-1]} after {last[0]}: its unit looks wrong"
        return f"{name}: not sent, {line.symbol} {why}", Blocker.GATE
    if line.leverage == 5:
        if wild := _wild_market(line, bars):
            return f"{name}: not sent, {line.symbol}: {wild}", Blocker.GATE
        if murk := _unclear_trend(bars):
            said = f"{name}: not sent, {line.symbol} five times needs a clear trend: {murk}"
            return said, Blocker.GATE
    return None


def _wild_market(line: Line, bars: Sequence[Bar]) -> str | None:
    """Why a five-times line's market (its latest moves over its leverage) swings too much for a
    buy, by the one swing rule (risk.five_times_refusal), or cannot be judged; None: calm."""
    closes = [float(bar.close) for bar in bars[-risk.SWING_DAYS - 1 :]]
    moves = tuple((b / a - 1) / line.leverage for a, b in pairwise(closes))
    if len(moves) < risk.SWING_DAYS:
        return f"{len(moves)} daily moves, under {risk.SWING_DAYS}: its swing cannot be judged"
    return risk.five_times_refusal(Decimal(line.leverage), moves)


def _unclear_trend(bars: Sequence[Bar]) -> str | None:
    """Why a five-times line's last 200 closes are not a clear trend (his 22 Dec: last close over
    its 50-day and 200-day averages, the 50-day over the 200-day), or None when they are."""
    closes = [bar.close for bar in bars[-200:]]
    if len(closes) < 200:
        return f"only {len(closes)} closes of the 200 it needs"
    if not all(c.is_finite() for c in closes):
        return "a close among its last 200 is not a number"
    fifty, two_hundred = sum(closes[-50:]) / 50, sum(closes) / 200
    if not closes[-1] > fifty > two_hundred or not closes[-1] > two_hundred:
        return f"last close {closes[-1]}, 50-day {fifty:.4f}, 200-day {two_hundred:.4f}"
    return None


def _send(
    root: Path,
    broker: Broker,
    order: Order | Sale,
    settings: Settings,
    tell: book.Tell | None,
    held: Standing | None,
    pounds: Exposure | None = None,
    moves: Mapping[str, tuple[float, ...]] | None = None,
    round_: Sequence[book.Sent] = (),
    traded: Decimal | None = None,
) -> book.Sent:
    """Send through the one door; its refusal is the order's answer, kept with the day's
    under the blocker the send path names, else the broker door's. So is a broker's word that did
    not agree on a line then read again as the book has it (book._disagreed, no one to tell): its
    fills are the answer's, under the id it went by (book_parts.retry_id, which says an -r1 for
    one the desk cancelled today), and the round's other lines go on. THE ROUND'S ONE CAP: once its
    answers asked the broker MAX_ORDERS times (_asked), the order is CARRIED."""
    if _asked(round_) >= paper.MAX_ORDERS:
        words = f"{order.order_id}: not sent today, the round's {paper.MAX_ORDERS} orders spent"
        return book.Sent(order.order_id, 0, f"{words} (the step's time)", Blocker.CARRIED)
    if isinstance(order, Order) and (no := twin_refusal(root, order, settings, moves)):
        return book.Sent(order.order_id, 0, no, Blocker.GATE)
    from desk.command import CAPITAL  #: command imports this

    settings = replace(settings, pot=CAPITAL)  #: never the capital of the side's own settings
    try:
        sent = book.send(root, broker, order, settings, tell, held, pounds, moves, traded)
    except Stopped as stopped:
        sent = book.Sent(order.order_id, 0, str(stopped), stopped.blocker)
    except Refused as refused:
        sent = book.Sent(order.order_id, 0, str(refused), Blocker.BROKER)
    except placing.Unprotected as odd:
        cut, today = Report(order.order_id, (), None), datetime.now(UTC).date()
        went = retry_id(root, order.order_id, cut, today) or order.order_id
        filled = sum(abs(f.quantity) for f in book.fills(root) if f.order_id == went)
        sent = book.Sent(went, filled, str(odd), Blocker.BROKER)
    if isinstance(order, Order) and sent.filled:
        _park_if_bought_again(root, order.line.symbol)
    return replace(sent, asked=order.quantity)


def twin_lines(root: Path) -> tuple[str, ...]:
    """The holding's four lines while its switch file (BALANCED) is in the desk's folder, else
    none: with the file there a rule's buy moving with one of them is refused (twin_refusal)."""
    from desk.balanced import BALANCED_LINES, BALANCED_SWITCH  #: balanced imports this module

    if not (root / BALANCED_SWITCH).exists():
        return ()
    return tuple(ln.symbol for ln in BALANCED_LINES)


def twin_refusal(
    root: Path,
    order: Order,
    settings: Settings,
    moves: Mapping[str, tuple[float, ...]] | None,
) -> str | None:
    """A desk buy by a rule of a line that moves with one of the holding's four lines over the
    correlation cap, refused by name while the holding is on (twin_lines); the four themselves are
    the holding's to buy. A return series not read is said, not let through: could not tell."""
    four = twin_lines(root)
    symbol = order.line.symbol
    if not four or symbol in four or book.side_of(order.order_id) is not book.Side.DESK:
        return None
    returns = moves or {}
    if symbol not in returns or any(s not in returns for s in four):
        return f"{order.order_id}: not sent, {symbol} could not be told apart from the holding"
    rho = risk.correlated_with(
        returns[symbol], {s: returns[s] for s in four}, float(settings.correlation)
    )
    return None if rho is None else f"{order.order_id}: not sent, {symbol} is {rho}"


def _park_if_bought_again(root: Path, symbol: str) -> None:
    """THE PARKER'S OWN PARKING: when a line's filled buys of the day pass the one limit
    (risk.lines_bought_too_often), park it under the desk's name (handpark), so the next buy is
    refused by name; its sales and stops go on."""
    buys = [f for f in book.fills(root) if f.symbol == symbol and f.quantity > 0]
    if not buys:
        return
    today = max(f.day for f in buys)
    bought = tuple(f for f in buys if f.day == today)
    if risk.lines_bought_too_often(bought):
        said = len({f.order_id for f in bought})  # for the words only; risk decides
        why = f"{said} buys filled on {today}, more than {risk.BUYS_PER_LINE_PER_DAY}"
        handpark.park(root, symbol, PARKER, why)


def _asked(round_: Sequence[book.Sent]) -> int:
    """The times a round's answers asked the broker (filled or refused there): an id answered
    again after it reached the broker (a fill, or done) is its old report, never a new ask. A stop
    the broker did not move (`<id>-stop`, restop.move) is no order of the round's: not counted."""
    reached: set[str] = set()
    asks = 0
    for a in (a for a in round_ if not a.order_id.endswith("-stop")):
        asks += a.blocker in (None, Blocker.BROKER) and a.order_id not in reached
        if a.filled or a.blocker is None:
            reached.add(a.order_id)
    return asks


def sold_refusal(
    root: Path, name: str, symbol: str, day: date, sides: Sequence[str]
) -> tuple[str, Blocker] | None:
    """Why a buy is not sent when its line was sold this morning by any of `sides` (the book's
    kinds: the desk's own `desk`, the zoo's `zoo`, the incubation's `inc`): its words and HELD."""
    if any(
        f.symbol == symbol and f.day == day and f.quantity < 0 and book.kind(f.order_id) in sides
        for f in book.fills(root)
    ):
        return f"{name}: not sent, {symbol} was sold this morning", Blocker.HELD
    return None
