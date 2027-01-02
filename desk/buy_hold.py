"""buy_hold - why no BUY may go to the paper account now, apart from what holds a sale too: a price
is refused because another login holds the session, or the last record kept has no profit
figure for the side that orders."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from desk import day_parts, paper
from desk.book_fills import Side, side_of
from desk.orders import Order, is_zoo


def _kept_inc(last: day_parts.Record) -> bool:
    """Whether the record kept the incubating side at all (RB-1294): by its figure or its worth.
    A record with no whole profit either is not one made before the side was kept."""
    return last.inc is not None or last.inc_worth is not None or last.profit is None


def _unfigured(root: Path, order: Order) -> date | None:
    """The day of the last record kept when it has no profit figure for the side that orders
    (RB-409, RB-1285): the loss limits and the restart rule are then judged on incomplete
    figures, whatever the week. None: it has one, or no record is kept yet."""
    kept = day_parts.records(root)
    if not kept:
        return None
    last = kept[-1]
    if side_of(order.order_id) is Side.INC and _kept_inc(last):
        figure = last.inc
    elif last.own is None and last.zoo is None:
        figure = last.profit
    elif is_zoo(order.order_id):
        figure = last.zoo
    else:
        figure = last.profit if last.own is None else last.own
    return last.day if figure is None else None


def why(root: Path, order: Order) -> str | None:
    """Why this buy is not sent, or None."""
    if refused := paper.prices_refused():
        return f"no price is given: {refused}"
    if bare := _unfigured(root, order):
        return f"{bare} has no profit figure for its side"
    return None
