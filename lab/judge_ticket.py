"""The paper ticket: a promoted board strategy's holding at the last close, made into the buys the
desk's own sizing rule makes on the desk's own capital, kept once a day; nothing here can send.

A strategy that passed is sized as the desk sizes its own; one on paper trial (`judge_trial`),
or among the best five of the weather now (`judge_top`), buys one share a line. None gets one while
a halt is in force or the last pre-flight was a NO-GO.
What to hold is decided on the board's own series, each fund's with its dividends in, read up to
the last finished session (`judge_fresh.reader`), and refused by name when older; the buy is priced
at the fund's price as traded. The board keeps no decision: each is made anew here.

A faithful card's row (RB-646) is bought by what is its own (`card`): its funds, the fill its card
names, and its part of the capital at the size its answer named. Short of a pass it is on paper
alone, one share a line, UNPROVEN, and no reader of a pass (`judge_trial.passed`) sees it."""

import json
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

from desk import halt, orders
from desk.command import CAPITAL, PREFLIGHTS
from desk.lines import TAG, Line
from desk.store import Bar
from desk.strategy import Action, Decision
from lab import (
    card_board,
    card_freeze,
    card_rows,
    judge_bench,
    judge_catalogue,
    judge_final,
    judge_fresh,
    judge_top,
    judge_trial,
    search_door,
)
from lab import judge_board as jb
from lab.judge_book import FULL
from lab.judge_strategies import THE_FOUR, Grid

TICKETS = Path("paper_tickets.jsonl")  #: in the desk's own folder, beside its other rule files
NO_GO_WITHIN = 40  #: a pre-flight line's head: its day, then its answer
TRIAL_SHARES = 1  #: a paper trial's buy, whatever the desk's own size would be
#: the answers a card may have a ticket on, a trial's on paper alone
STANDS = (judge_final.Verdict.PASSED.value, judge_final.Verdict.PAPER_TRIAL.value)


class Late(ValueError):
    """A card in standing whose own prices cannot be read to the last session: no word on it."""


class Own(NamedTuple):
    """What is a card's row's own on its ticket."""

    whole: bool  #: passed on every rung and on its last year; else on paper alone
    day: date  #: the close it was decided on
    fill: str  #: when its card buys, of `card_rows.FILLS`
    parts: tuple[tuple[Line, Bar, Decimal], ...]  #: a fund held, its bar, its part of the capital


def _last(door: Callable[[Line], Sequence[Bar]], funds: Sequence[Line]) -> list[Bar]:
    """Each fund's bar as traded on the last session all of them hold."""
    read = [{b.day: b for b in door(fund)} for fund in funds]
    days = sorted(set.intersection(*(set(r) for r in read)))
    if not days:
        raise ValueError(f"the funds share no session: {', '.join(f.symbol for f in funds)}")
    return [r[days[-1]] for r in read]


def _room(weight: int | Decimal, size: float) -> orders.Settings:
    """The desk's settings whose one line's room is the fund's share of the capital, never more
    than the desk's own room for a line (a fifth of the capital)."""
    desk = orders.Settings(CAPITAL)
    return orders.Settings(
        min(CAPITAL * weight * Decimal(str(size)) / FULL, desk.capital / desk.holdings), holdings=1
    )


def _decided(
    name: str, door: Callable[[Line], Sequence[Bar]], funds: Sequence[Line], day: date
) -> Grid:
    """The strategy's decision at `day`'s close, made anew as the board made those it judged: on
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
    if name in THE_FOUR:
        grid = THE_FOUR[name](closes)
    elif name in search_door.names():  #: the frozen list's, on the sessions' days as the board
        grid = search_door.decided(name, closes, tuple(b.day for b in whole[0]))
    else:
        grid = judge_catalogue.decided(name, whole)
    decision: Grid = grid[-1]
    return decision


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


def _standing(name: str, data: Path) -> tuple[bool, Decimal]:
    """Whether a card's row passed whole, and the size its answer named; ValueError, with why, for
    one that may have no ticket: its card not confirmed or its row not as frozen, no pass or trial
    from the ladder as it is now, another row than the one judged, off the paper bench, a last
    year opened and not passed, or no size."""
    if why := card_board.gate(name):
        raise ValueError(why)
    answer = judge_trial.sound(data).get(name, {})
    if answer.get("verdict") not in STANDS:
        raise ValueError("its newest answer from the board is no pass and no trial")
    seat, kept = judge_bench.kept(data, name, answer)
    if kept["row"] != card_freeze.mark(name):
        raise ValueError("its row or the engine changed since the board judged it")
    if not seat.on:
        raise ValueError(f"the paper bench keeps it off, by {', '.join(seat.why)}")
    whole = name in judge_trial.passed(data)
    if not whole and judge_trial._opening(data, name).exists():
        raise ValueError("its last year was opened and is not passed")
    size = kept["size"]
    if not isinstance(size, int | float) or not 0 < size < float("inf"):
        raise ValueError(f"its answer names no size, but {size}")
    return whole, Decimal(str(size))


def card(name: str, door: judge_fresh.Door, data: Path, now: datetime) -> Own:
    """A card's own ticket at the last session finished by `now`, decided as the board decided it
    (`card_board.read`); ValueError by name where it may have none, `Late` where it stands and its
    prices do not reach that session whole."""
    head = f"{name}: no paper ticket, "
    try:
        whole, size = _standing(name, data)
        row = card_rows.one(name, card_rows.CARDS)
    except ValueError as why:
        raise ValueError(f"{head}{why}") from why
    raw = getattr(door, "traded", door)
    try:
        read = dict.fromkeys((card_board.MARKET, *row.lines, *row.reads))
        funds = {fund: card_board._listed(fund) for fund in read}
        found = judge_fresh.faults(
            lambda line: (door if line.symbol.endswith(TAG) else raw)(line), now, (*funds.values(),)
        )
        if found:
            raise ValueError(found[0])
        fed = card_board.read(name, door)
    except ValueError as why:
        raise Late(f"{head}{why}") from why
    ends = (card_board.MARKET, card_board.CASH)
    lines = [ends[0], *(fund for fund in row.lines if fund not in ends), ends[1]]
    asked = {fund: int(fed.decided[-1, lines.index(fund)]) for fund in row.lines}
    parts = tuple(
        (funds[fund], raw(funds[fund])[-1], size * weight / FULL)
        for fund, weight in asked.items()
        if weight > 0
    )
    return Own(whole, fed.days[-1], row.fill, parts)


def card_buys(name: str, own: Own, root: Path, fx: Decimal) -> tuple[orders.Order, ...]:
    """A card's buys at its own size, whole shares and never one more, no line over the desk's own
    room; on paper alone one share of each. Each kept once with its fill and its part."""
    made = []
    for fund, bar, part in own.parts:
        buy = Decision(name.replace("-", " "), fund.symbol, bar.day, Action.BUY)
        order = orders.size(buy, fund, bar.close, fx, _room(part * FULL, 1.0), {})  #: the part is the judged size already
        made.append(order if own.whole else replace(order, quantity=TRIAL_SHARES))
    paper = {} if own.whole else {"tier": "paper trial", "label": judge_bench.BENCH_LABEL}
    for order, (_, _, part) in zip(made, own.parts, strict=True):
        _keep(root, (order,), {**paper, "fill": own.fill, "part": str(part)})
    return tuple(made)


def _keep(root: Path, made: Sequence[orders.Order], tier: dict[str, str]) -> None:
    """Add each order to the tickets kept in `root`, with its tier; one already there is left."""
    path = root / TICKETS
    kept: set[str] = set()
    if path.exists():
        with path.open(encoding="utf-8") as rows:
            kept = {json.loads(row)["order"] for row in rows}
    with path.open("a", encoding="utf-8") as out:
        for order in made:
            if order.order_id not in kept:
                row = {"order": order.order_id, "shares": order.quantity} | tier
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
    the prices are not those of the last session finished by `now` (the clock's, unless told). A
    card's row is bought by what is its own (`card`, `card_buys`)."""
    if why := _stopped(root, strategy):
        raise ValueError(f"{strategy}: no paper ticket, {why}")
    if strategy in card_board.names():
        own = card(strategy, door, data or root, now or datetime.now(UTC))
        return card_buys(strategy, own, root, fx)
    if found := judge_fresh.faults(door, now or datetime.now(UTC)):
        raise ValueError(f"{strategy}: no paper ticket, {found[0]}")
    data, funds = data or root, jb.funds()
    last = _last(door, funds)
    passed = strategy in judge_trial.passed(data)
    trial = judge_trial.on_trial(data) + judge_top.on_trial(data, last[0].day)
    if not passed and strategy not in trial:
        raise ValueError(
            f"{strategy}: no paper ticket, its newest answer from the board is no pass and no trial"
        )
    size = judge_final.judged_size(data / judge_final.VERDICTS, strategy)
    if not size > 0:  #: never bigger than it was judged at, and never a size guessed (O738)
        raise ValueError(f"{strategy}: no paper ticket, its answer names no size it was judged at")
    held = _decided(strategy, door, funds, last[0].day)
    said = strategy.replace("-", " ")  #: an order's id is day-strategy-line, read by its hyphens
    made = tuple(
        orders.size(
            Decision(said, fund.symbol, bar.day, Action.BUY),
            fund,
            bar.close,
            fx,
            _room(int(weight), size),
            {},
        )
        for fund, bar, weight in zip(funds, last, held, strict=True)
        if weight > 0
    )
    if not passed:
        made = tuple(replace(order, quantity=TRIAL_SHARES) for order in made)
    _keep(root, made, {} if passed else {"tier": "paper trial"})
    return made
