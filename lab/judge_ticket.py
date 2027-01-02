"""The paper ticket: a promoted board strategy's holding at the last close, made into the buys the
desk's own sizing rule makes on the desk's own capital, kept once a day; nothing here can send.

A strategy that passed is sized as the desk sizes its own; one on paper trial (`judge_trial`),
or among the best five of the weather now (`judge_top`), buys one share a line. None gets one while
a halt is in force or the last pre-flight was a NO-GO.
What to hold is decided on the board's own series, each fund's with its dividends in, read up to
the last finished session (`judge_fresh.reader`), and refused by name when older; the buy is priced
at the fund's price as traded. The board keeps no decision: each is made anew here.

A faithful card's row is decided by `card_board.read`, as the board judged it, on its own funds and
prices. One the desk cannot trade as it was judged (`barred`) is refused by name."""

import json
import sqlite3
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np

from desk import halt, orders
from desk.command import CAPITAL, PREFLIGHTS
from desk.lines import TAG, TRADED, Line
from desk.store import Bar
from desk.strategy import Action, Decision
from lab import (
    card_board,
    card_freeze,
    card_rows,
    find_row,
    judge_catalogue,
    judge_facts,
    judge_final,
    judge_fresh,
    judge_inputs,
    judge_rung_command,
    judge_top,
    judge_trial,
)
from lab import judge_board as jb
from lab.judge_book import FULL
from lab.judge_strategies import Grid
from lab.ladder_parts import PROXIES
from lab.universe_parts import BROAD

TICKETS = Path("paper_tickets.jsonl")  #: in the desk's own folder, beside its other rule files
NO_GO_WITHIN = 40  #: a pre-flight line's head: its day, then its answer
START_PART = Decimal("0.25")  #: real money starts at a quarter of the judged size (O742)
TRIAL_SHARES = 1  #: a paper trial's buy, whatever the desk's own size would be
#: a United States fund -> the London one the desk buys for it: each kind's, and the S&P 500's
TWIN = dict(BROAD.values()) | {us: london for london, us in PROXIES.items()}
DESK_FILL = "next_open"  #: the one fill of a card's that the desk's rounds, after an open, can meet


class Late(ValueError):
    """A strategy whose own prices do not reach the last finished session whole: nothing is known of
    what it wants now, which is no word to sell."""


def _last(door: Callable[[Line], Sequence[Bar]], funds: Sequence[Line]) -> list[Bar]:
    """Each fund's bar as traded on the last session all of them hold."""
    read = [{b.day: b for b in door(fund)} for fund in funds]
    days = sorted(set.intersection(*(set(r) for r in read)))
    if not days:
        raise ValueError(f"the funds share no session: {', '.join(f.symbol for f in funds)}")
    return [r[days[-1]] for r in read]


def _room(weight: int, size: float) -> orders.Settings:
    """The desk's settings whose one line's room is the fund's share of the capital, never more
    than the desk's own room for a line (a fifth of the capital)."""
    desk = orders.Settings(CAPITAL)
    return orders.Settings(
        min(CAPITAL * weight * Decimal(str(size)) / FULL, desk.capital / desk.holdings), holdings=1
    )


def _decided(
    name: str, door: Callable[[Line], Sequence[Bar]], funds: Sequence[Line], day: date
) -> Grid:
    """The strategy's decisions to `day`'s close, made anew as the board made those it judged: on
    each fund's price with its dividends in, from the last fund's first day. Refused by name
    unless those prices end on `day` too, no fund lacking a session; a rule of the frozen list
    (`search_door`) not frozen, or changed since, is refused by name."""
    lines = [replace(fund, symbol=fund.symbol + TAG) for fund in funds]
    twins = [list(door(line)) for line in lines]
    if any(not twin or twin[-1].day != day for twin in twins):
        raise ValueError(f"{name}: no paper ticket, its prices with dividends end on another day")
    start = max(twin[0].day for twin in twins)
    whole = [[b for b in twin if b.day >= start] for twin in twins]
    if any([b.day for b in twin] != [b.day for b in whole[0]] for twin in whole):
        raise ValueError(f"{name}: no paper ticket, a fund lacks a session another has")
    closes = jb._whole({ln.symbol: b for ln, b in zip(lines, whole, strict=True)}, lines)
    return jb.decide(name, whole, closes, [b.day for b in whole[0]])[0]


class Wait(NamedTuple):
    """Why a strategy waits for a price to be checked, "" when it does not, and the London lines it
    would hold were the jump not there: none of them is sold on it."""

    why: str
    kept: tuple[str, ...]


Door = Callable[[Line], Sequence[Bar]]


def _jumped(door: Door, fund: Line) -> tuple[str, Door]:
    """The first jump of a fund's that no record explains, in words, or "", and the door as it would
    be without any: each price before one moved by its size."""
    line, found = replace(fund, symbol=fund.symbol + TAG), judge_fresh.jumps(door, fund)
    bars, late = list(door(line)), {day for symbol, day, _ in found if symbol != fund.symbol}

    def split(some: Sequence[Bar]) -> judge_inputs.Refusal | None:
        days, pence = [b.day for b in some], [float(b.close * 100) for b in some]
        return judge_rung_command.jump(fund.symbol, days, pence)

    got = split(bars)
    if not found and not got:
        return "", door
    times, made = Decimal(1), bars[-1:]
    for before, on in reversed(list(pairwise(bars))):
        if on.day in late or split((before, on)):
            times *= on.close / before.close
        prices = {k: getattr(before, k) * times for k in ("open", "high", "low", "close")}
        made.append(replace(before, **prices))
    made.reverse()
    why = judge_fresh.jump(door, fund) or f"{fund.symbol} {got}"
    return why, lambda asked: made if asked.symbol == line.symbol else door(asked)


def _card_doubt(name: str, door: Door) -> Wait:
    """A card's wait: on any such jump in a fund it holds or reads, for its decision cannot be
    trusted; every other fund it may hold is kept."""
    row = card_rows.one(name, card_rows.CARDS)
    read = dict.fromkeys((card_board.MARKET, *row.lines, *row.reads))
    funds = [card_board._listed(f) for f in read if f not in card_board._published()]
    try:
        found = {fund.symbol: why for fund in funds if (why := _jumped(door, fund)[0])}
    except (LookupError, ValueError, OSError, sqlite3.Error) as lost:  #: its lines are kept
        raise Late(f"{name}: no paper ticket, its prices cannot be read now: {lost}") from lost
    kept = sorted(TWIN[f] for f in row.lines if found and f not in found and f in TWIN)
    return Wait(next(iter(found.values()), ""), tuple(kept))


def doubt(name: str, door: Door) -> Wait:
    """Whether a strategy of the board waits for a jump nobody checked: in a fund it holds or ever
    held, or in one it only reads, told by its decision being another with the jump taken out. It
    buys nothing, and what it would still hold without the jump is not sold; but a fund's own fall
    never keeps that fund from its sale. A jump that moves none of its decisions stops nothing.
    A card's row is told by `_card_doubt`."""
    if name in card_board.names():
        return _card_doubt(name, door)
    funds, tries, whole = jb.funds(), list[tuple[set[str], str, Door]](), door
    for fund in funds:
        why, without = _jumped(door, fund)
        if why:
            tries.append(({fund.symbol}, why, without))
            whole = _jumped(whole, fund)[1]
    if len(tries) > 1:  #: and with all of them out at once
        tries.append((set[str]().union(*(own for own, _, _ in tries)), tries[0][1], whole))
    day, said, kept = _last(door, funds)[0].day, "", set[str]()
    made = _decided(name, door, funds, day) if tries else np.zeros((1, len(funds)), dtype=np.int64)
    for own, why, without in tries:
        other = _decided(name, without, funds, day)[-1]
        if made[:, [f.symbol in own for f in funds]].any() or (other != made[-1]).any():
            said = said or why
            kept |= {f.symbol for f, part in zip(funds, other, strict=True) if part > 0} - own
    return Wait(said, tuple(TWIN[symbol] for symbol in sorted(kept)))


def barred(strategy: str) -> str:
    """Why a card's row may have no ticket whatever its prices say: it is not confirmed or not
    frozen, or the desk cannot trade it as it was judged; a find of the search never yet; "" when it
    may, or it is neither."""
    if strategy not in card_board.names():
        return find_row.NO_TICKET if find_row.is_find(strategy) else ""
    if why := card_board.gate(strategy):
        return why
    row = card_rows.one(strategy, card_rows.CARDS)
    if row.fill != DESK_FILL:
        done = card_board.TRADED_AT[row.fill]
        return f"it trades at {done}, and the desk buys only at the next open"
    london = {line.symbol: line for line in TRADED}
    for fund in row.lines:
        if card_board._listed(fund).factor != 1:
            return f"{fund} is leveraged or short"
        if fund not in TWIN:
            return f"no London fund on file stands for {fund}"
        if TWIN[fund] not in london:
            return f"{TWIN[fund]}, which stands for {fund}, is not a line the desk trades"
    return ""


def same_row(strategy: str, answer: Mapping[str, Any]) -> bool:
    """Whether a kept answer is of the card's row as it is now; true of any other strategy."""
    return strategy not in card_board.names() or answer.get("row") == card_freeze.mark(strategy)


Held = list[tuple[Line, Bar, int]]  #: each fund held, its bar as traded, its part of `FULL`


def _card(strategy: str, door: judge_fresh.Door, data: Path, now: datetime) -> Held:
    """What a card's row holds at the last session finished by `now`, as the board decides it."""
    head = f"{strategy}: no paper ticket, "
    if why := barred(strategy):
        raise ValueError(head + why)
    if not same_row(strategy, judge_trial.sound(data).get(strategy, {})):
        raise ValueError(f"{head}its row changed since the board judged it")
    row, traded = card_rows.one(strategy, card_rows.CARDS), getattr(door, "traded", door)
    read = [card_board._listed(f) for f in (card_board.MARKET, *row.lines, *row.reads)]

    def own(line: Line) -> Sequence[Bar]:
        return (door if line.adjusted else traded)(line)

    if found := judge_fresh.faults(own, now, tuple(dict.fromkeys(read))):
        raise Late(head + found[0])
    try:
        fed = card_board.read(strategy, door)
    except card_board.Waits as lacks:
        raise Late(f"{head}{lacks}") from lacks
    ends = card_board.MARKET, card_board.CASH  #: its grid: the market first, cash last
    grid = [ends[0], *(fund for fund in row.lines if fund not in ends), ends[1]]
    held = dict(zip(grid, fed.decided[-1], strict=True))
    funds = [card_board._listed(fund) for fund in row.lines if held[fund] > 0]
    return [(fund, traded(fund)[-1], int(held[fund.symbol])) for fund in funds]


def wanted(strategy: str, door: judge_fresh.Door, data: Path, now: datetime) -> Held:
    """What the strategy holds at the last close, by the code that judged it; `Late`, or another
    ValueError by name, where that cannot be said."""
    if strategy in card_board.names():
        return _card(strategy, door, data, now)
    funds = jb.funds()
    last = _last(door, funds)
    held = zip(funds, last, _decided(strategy, door, funds, last[0].day)[-1], strict=True)
    return [(fund, bar, int(weight)) for fund, bar, weight in held if weight > 0]


def _stopped(root: Path, strategy: str) -> str | None:
    """Why the desk in `root` buys nothing of the strategy's now: it is a machinery test, a halt is
    in force, or the last pre-flight is a NO-GO."""
    if judge_catalogue.machinery_test(strategy):
        return judge_catalogue.NOT_EVIDENCE
    if halts := halt.in_force(root):
        return f"a halt is in force: {halts[-1].why}"
    kept = root / PREFLIGHTS
    lines = kept.read_text(encoding="utf-8").splitlines() if kept.exists() else []  # bounded: a day
    newest = lines[-1] if lines else ""
    return "the last pre-flight is NO-GO" if ": NO-GO" in newest[:NO_GO_WITHIN] else None


def _keep(root: Path, made: Sequence[orders.Order], tier: Mapping[str, object]) -> None:
    """Add each order to the tickets kept in `root`, with its tier; one already there is left."""
    path = root / TICKETS
    kept: set[str] = set()
    if path.exists():
        with path.open(encoding="utf-8") as rows:
            kept = {json.loads(row)["order"] for row in rows}
    with path.open("a", encoding="utf-8") as out:
        for order in made:
            if order.order_id not in kept:
                row = {"order": order.order_id, "shares": order.quantity, **tier}
                out.write(json.dumps(row) + "\n")


def make(
    strategy: str,
    door: Callable[[Line], Sequence[Bar]],
    root: Path,
    fx: Decimal,
    data: Path | None = None,
    now: datetime | None = None,
) -> tuple[orders.Order, ...]:
    """The buys of `strategy`'s holding at the last close, each kept once in `root`: for one whose
    newest answer kept in `data` (`root` unless told) is a pass, sized as the desk sizes its own on
    each fund's share of the capital (fx: pounds per dollar); for one on paper trial, one share a
    line of that same order. Any other name is refused, and every name while buying is stopped or
    the prices are not those of the last session finished by `now` (the clock's, unless told)."""
    if why := _stopped(root, strategy):
        raise ValueError(f"{strategy}: no paper ticket, {why}")
    data, now, card = data or root, now or datetime.now(UTC), strategy in card_board.names()
    if not card and (found := judge_fresh.faults(door, now)):  #: a card's own are asked with it
        raise ValueError(f"{strategy}: no paper ticket, {found[0]}")
    passed, trial = strategy in judge_trial.passed(data), judge_trial.on_trial(data)
    if not card:
        trial += judge_top.on_trial(data, _last(door, jb.funds())[0].day)
    if not passed and strategy not in trial:
        raise ValueError(
            f"{strategy}: no paper ticket, its newest answer from the board is no pass and no trial"
        )
    if jumped := barred(strategy) or doubt(strategy, door).why:
        raise ValueError(f"{strategy}: no paper ticket, {jumped}")
    size = judge_final.judged_size(data / judge_final.VERDICTS, strategy)
    if not size > 0:  #: never bigger than it was judged at, and never a size guessed (O738)
        raise ValueError(f"{strategy}: no paper ticket, its answer names no size it was judged at")
    said = strategy.replace("-", " ")  #: an order's id is day-strategy-line, read by its hyphens
    made = tuple(
        orders.size(
            Decision(said, fund.symbol, bar.day, Action.BUY),
            fund,
            bar.close,
            fx,
            _room(weight, size * float(START_PART) if passed else size),
            {},
        )
        for fund, bar, weight in wanted(strategy, door, data, now)
    )
    if not passed:
        made = tuple(replace(order, quantity=TRIAL_SHARES) for order in made)
    beside = judge_facts.mark(judge_facts.soak(strategy, data))
    _keep(root, made, beside | ({} if passed else {"tier": "paper trial"}))
    return made
