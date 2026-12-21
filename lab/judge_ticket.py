"""The paper ticket: a promoted board strategy's holding at the last close, made into the buys the
desk's own sizing rule makes on the desk's own capital, kept once a day; nothing here can send.

What to hold is decided on the prices the board judged, each fund's with its dividends in; the buy
is priced at the fund's price as traded. The board keeps no decision: each is made anew here."""

import json
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import orders
from desk.command import CAPITAL
from desk.lines import TAG, Line
from desk.store import Bar
from desk.strategy import Action, Decision
from lab import judge_board as jb
from lab import judge_catalogue
from lab.judge_book import FULL
from lab.judge_final import VERDICTS, passed_strategies
from lab.judge_strategies import THE_FOUR, Grid

TICKETS = Path("paper_tickets.jsonl")  #: in the desk's own folder, beside its other rule files


def _last(door: Callable[[Line], Sequence[Bar]], funds: Sequence[Line]) -> list[Bar]:
    """Each fund's bar as traded on the last session all of them hold."""
    read = [{b.day: b for b in door(fund)} for fund in funds]
    days = sorted(set.intersection(*(set(r) for r in read)))
    if not days:
        raise ValueError(f"the funds share no session: {', '.join(f.symbol for f in funds)}")
    return [r[days[-1]] for r in read]


def _room(weight: int) -> orders.Settings:
    """The desk's settings whose one line's room is the fund's share of the capital, never more
    than the desk's own room for a line (a fifth of the capital)."""
    desk = orders.Settings(CAPITAL)
    return orders.Settings(min(CAPITAL * weight / FULL, desk.capital / desk.holdings), holdings=1)


def _decided(
    name: str, door: Callable[[Line], Sequence[Bar]], funds: Sequence[Line], day: date
) -> Grid:
    """The strategy's decision at `day`'s close, made anew as the board made those it judged: on
    each fund's price with its dividends in, from the last fund's first day. Refused by name
    unless those prices end on `day` too, no fund lacking a session."""
    lines = [replace(fund, symbol=fund.symbol + TAG) for fund in funds]
    twins = [list(door(line)) for line in lines]
    if any(not twin or twin[-1].day != day for twin in twins):
        raise ValueError(f"{name}: no paper ticket, its prices with dividends end on another day")
    start = max(twin[0].day for twin in twins)
    whole = [[b for b in twin if b.day >= start] for twin in twins]
    if any([b.day for b in twin] != [b.day for b in whole[0]] for twin in whole):
        raise ValueError(f"{name}: no paper ticket, a fund lacks a session another has")
    closes = jb._whole({ln.symbol: b for ln, b in zip(lines, whole, strict=True)}, lines)
    grid = THE_FOUR[name](closes) if name in THE_FOUR else judge_catalogue.decided(name, whole)
    decision: Grid = grid[-1]
    return decision


def make(
    strategy: str,
    door: Callable[[Line], Sequence[Bar]],
    root: Path,
    fx: Decimal,
    data: Path | None = None,
) -> tuple[orders.Order, ...]:
    """The buys of `strategy`'s holding at the last close, sized as the desk sizes its own on each
    fund's share of the capital (fx: pounds per dollar), each kept once in `root`; any name but
    the board's four is refused unless it is a catalogue rule whose newest answer kept in `data`
    (`root` unless told) is a pass."""
    if strategy not in THE_FOUR and strategy not in passed_strategies((data or root) / VERDICTS):
        raise ValueError(
            f"{strategy}: no paper ticket, its newest answer from the board is no pass"
        )
    funds = jb.funds()
    last = _last(door, funds)
    held = _decided(strategy, door, funds, last[0].day)
    said = strategy.replace("-", " ")  #: an order's id is day-strategy-line, read by its hyphens
    made = tuple(
        orders.size(
            Decision(said, fund.symbol, bar.day, Action.BUY),
            fund,
            bar.close,
            fx,
            _room(int(weight)),
            {},
        )
        for fund, bar, weight in zip(funds, last, held, strict=True)
        if weight > 0
    )
    path = root / TICKETS
    kept: set[str] = set()
    if path.exists():
        with path.open(encoding="utf-8") as rows:
            kept = {json.loads(row)["order"] for row in rows}
    with path.open("a", encoding="utf-8") as out:
        for order in made:
            if order.order_id not in kept:
                out.write(json.dumps({"order": order.order_id, "shares": order.quantity}) + "\n")
    return made
