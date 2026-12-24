"""The paper ticket: a promoted board strategy's holding at the last close, made into the buys the
desk's own sizing rule makes on the desk's own capital, kept once a day; nothing here can send.

A strategy that passed is sized as the desk sizes its own; one on paper trial (`judge_trial`),
or among the best five of the weather now (`judge_top`), buys one share a line. None gets one while
a halt is in force or the last pre-flight was a NO-GO.
What to hold is decided on the board's own series, each fund's with its dividends in, read up to
the last finished session (`judge_fresh.reader`), and refused by name when older; the buy is priced
at the fund's price as traded. The board keeps no decision: each is made anew here."""

import json
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from desk import halt, orders
from desk.command import CAPITAL, PREFLIGHTS
from desk.lines import TAG, Line
from desk.store import Bar
from desk.strategy import Action, Decision
from lab import (
    card_board,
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
START_PART = Decimal("0.25")  #: real money starts at a quarter of the judged size (O742)
TRIAL_SHARES = 1  #: a paper trial's buy, whatever the desk's own size would be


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
    """Why the desk in `root` buys nothing of the strategy's now: it is a machinery test, or a
    faithful card's row, whose own funds and fill no ticket reads yet, a halt is in force, or the
    last pre-flight is a NO-GO."""
    if strategy in card_board.names():
        return "a card's row trades its own funds, which no ticket reads yet"
    if judge_catalogue.machinery_test(strategy):
        return judge_catalogue.NOT_EVIDENCE
    if halts := halt.in_force(root):
        return f"a halt is in force: {halts[-1].why}"
    kept = root / PREFLIGHTS
    lines = kept.read_text(encoding="utf-8").splitlines() if kept.exists() else []  # bounded: a day
    newest = lines[-1] if lines else ""
    return "the last pre-flight is NO-GO" if ": NO-GO" in newest[:NO_GO_WITHIN] else None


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
    the prices are not those of the last session finished by `now` (the clock's, unless told)."""
    if why := _stopped(root, strategy):
        raise ValueError(f"{strategy}: no paper ticket, {why}")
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
            _room(int(weight), size * float(START_PART) if passed else size),
            {},
        )
        for fund, bar, weight in zip(funds, last, held, strict=True)
        if weight > 0
    )
    if not passed:
        made = tuple(replace(order, quantity=TRIAL_SHARES) for order in made)
    _keep(root, made, {} if passed else {"tier": "paper trial"})
    return made
