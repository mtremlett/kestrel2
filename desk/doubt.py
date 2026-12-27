"""doubt - THE PRICES IN DOUBT (O848). On paper a red price check halts no buying; what it found is
kept here by the pre-flight, whole, until one reads the check green. While it stands each buy is
asked, alone: a line the check found wrong is not bought; one with no live price waits and is owed
once more; one priced over a tenth under the live price is refused (orders.gate refuses one as far
over it on any day). A sale is never asked."""

from __future__ import annotations

import re
from pathlib import Path

from desk.halt import Blocker, Stopped
from desk.orders import Order, is_intraday

DOUBTED = "prices_in_doubt.txt"  #: in the desk's records: what the red price check found


def keep(root: Path, found: str) -> None:
    """Keep what the price check found wrong; nothing found ends the doubt."""
    if found:
        (root / DOUBTED).write_text(found, encoding="utf-8")
    else:
        (root / DOUBTED).unlink(missing_ok=True)


def ask(root: Path, order: Order) -> None:
    """Refuse a buy the doubt reaches (Stopped). An intraday order's own price is the broker's
    newest five-minute bar, so it is its live price."""
    path, symbol = root / DOUBTED, order.line.symbol
    if not path.exists():
        return
    found = path.read_text(encoding="utf-8")  # bounded: one price check's findings
    if re.search(rf"(?<![\w.]){re.escape(symbol)}(?![\w.])", found):
        why = f"the price check found {symbol} wrong; it waits for a green one"
        raise Stopped(Blocker.GATE, f"{order.order_id}: {why}")
    live = order.price if is_intraday(order.order_id) else order.market
    if live is None:
        why = f"prices are in doubt and {symbol} has no live price yet"
        raise Stopped(Blocker.CARRIED, f"{order.order_id}: waits, {why}")
    if live - order.price > live / 10:
        why = f"{symbol} sized on {order.price}, more than a tenth under its live price {live:.2f}"
        raise Stopped(Blocker.GATE, f"{order.order_id}: {why}")
