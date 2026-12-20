"""The paper ticket: a promoted board strategy's holding at the last close, made into the buys the
desk's own sizing rule makes on the desk's own capital, kept once a day; nothing here can send."""

import json
from collections.abc import Callable, Sequence
from decimal import Decimal
from pathlib import Path

import numpy as np

from desk import orders
from desk.command import CAPITAL
from desk.lines import Line
from desk.store import Bar
from desk.strategy import Action, Decision
from lab import judge_board as jb
from lab.judge_book import FULL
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


def make(
    strategy: str, door: Callable[[Line], Sequence[Bar]], root: Path, fx: Decimal
) -> tuple[orders.Order, ...]:
    """The buys of `strategy`'s holding at the last close, sized as the desk sizes its own on each
    fund's share of the capital (fx: pounds per dollar), each kept once in `root`; a strategy the
    board does not hold is refused."""
    if strategy not in THE_FOUR:
        raise ValueError(f"no board strategy named {strategy}")
    funds = jb.funds()
    grid, last = _closes(door, funds)
    held = THE_FOUR[strategy](grid)[-1]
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
