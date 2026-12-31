"""buy_hold - why no BUY may go to the paper account now, apart from what holds a sale too: a price
is refused because another login holds the session, or the week's last record has no profit
figure for the side that orders."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from desk import day_parts, paper
from desk.orders import Order, is_zoo


def _unfigured(root: Path, today: date, order: Order) -> date | None:
    """The day of this week's last record when it has no profit figure for the side that orders
    (RB-409): the week's loss limit is then judged on incomplete figures. None: it has one, or no
    record of this week stands (an earlier week's never stops a buy)."""
    kept = day_parts.records(root)
    last = kept[-1] if kept else None
    if last is None or last.day.isocalendar()[:2] != today.isocalendar()[:2]:
        return None
    if last.own is None and last.zoo is None:
        figure = last.profit
    elif is_zoo(order.order_id):
        figure = last.zoo
    else:
        figure = last.profit if last.own is None else last.own
    return last.day if figure is None else None


def why(root: Path, today: date, order: Order) -> str | None:
    """Why this buy is not sent, or None."""
    if refused := paper.prices_refused():
        return f"no price is given: {refused}"
    if bare := _unfigured(root, today, order):
        return f"{bare} has no profit figure for its side"
    return None
