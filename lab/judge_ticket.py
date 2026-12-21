"""The paper ticket: a promoted board strategy's holding at the last close, made into the buys the
desk's own sizing rule makes on the desk's own capital, kept once a day; nothing here can send.

A catalogue rule's decisions are never kept by the board: they are made anew here by its name."""

import json
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import numpy as np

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


def _closes(door: Callable[[Line], Sequence[Bar]], funds: Sequence[Line]) -> tuple[Grid, list[Bar]]:
    """The funds' closes in whole pence on the sessions all hold, and each fund's last bar."""
    read = [{b.day: b for b in door(fund)} for fund in funds]
    days = sorted(set.intersection(*(set(r) for r in read)))
    if not days:
        raise ValueError(f"the funds share no session: {', '.join(f.symbol for f in funds)}")
    grid = np.array([[round(r[d].close * 100) for r in read] for d in days], dtype=np.int64)
    return grid, [r[days[-1]] for r in read]


def _room(weight: int) -> orders.Settings:
    """The desk's settings whose one line's room is the fund's share of the capital, never more
    than the desk's own room for a line (a fifth of the capital)."""
    desk = orders.Settings(CAPITAL)
    return orders.Settings(min(CAPITAL * weight / FULL, desk.capital / desk.holdings), holdings=1)


def _catalogue(
    name: str, door: Callable[[Line], Sequence[Bar]], funds: Sequence[Line], day: date, data: Path
) -> Grid:
    """A catalogue rule's decision at `day`'s close, made anew as the board made those it judged:
    on each fund's price with its dividends in, from the last fund's first day. Refused by name
    unless its newest final answer kept in `data` is PASSED and those prices end on `day` too."""
    if name not in passed_strategies(data / VERDICTS):
        raise ValueError(f"{name}: no paper ticket, its newest answer from the board is no pass")
    twins = [list(door(replace(fund, symbol=fund.symbol + TAG))) for fund in funds]
    if any(not twin or twin[-1].day != day for twin in twins):
        raise ValueError(f"{name}: no paper ticket, its prices with dividends end on another day")
    start = max(twin[0].day for twin in twins)
    whole = [[b for b in twin if b.day >= start] for twin in twins]
    if any([b.day for b in twin] != [b.day for b in whole[0]] for twin in whole):
        raise ValueError(f"{name}: no paper ticket, a fund lacks a session another has")
    decision: Grid = judge_catalogue.decided(name, whole)[-1]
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
    funds = jb.funds()
    grid, last = _closes(door, funds)
    if strategy in THE_FOUR:
        held = THE_FOUR[strategy](grid)[-1]
    else:
        held = _catalogue(strategy, door, funds, last[0].day, data or root)
    made = tuple(
        orders.size(
            Decision(strategy, fund.symbol, bar.day, Action.BUY),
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
