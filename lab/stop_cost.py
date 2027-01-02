"""stop_cost - WHAT EACH PAPER STOP SALE COST AGAINST THE PRICE IT SHOULD HAVE GOT (RB-794).

A stop sells by itself at the broker, so no fill moment is kept for it. It needs none:
`slippage.stop_targets` gives what each sale should have got, and the pot's kept cost counts the
desk's own the same way; this names them one by one. One that
cost over the A-GATE's limit times the table's charge for a stop is named. A sale with no saved
price, no kept level or no recorded buy waits and is never called good. The machinery test's sales
(the zoo's and the incubation's) are counted apart from the desk's own. It only tells.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from desk import book
from desk.lines import TRADED
from lab import slippage

OWN, TEST = "the desk's own", "the machinery test's"


def told(home: Path) -> list[str]:
    """A line for each stop sold dear, then the desk's own count and the machinery test's."""
    by_symbol = {line.symbol: line for line in TRADED}
    measured: dict[str, list[tuple[Decimal, Decimal]]] = {OWN: [], TEST: []}
    waiting = {OWN: 0, TEST: 0}
    named = []
    for sale, target in slippage.stop_targets(home):
        whose = OWN if book.side_of(sale.order_id) is book.Side.DESK else TEST
        if target is None:
            waiting[whose] += 1
            continue
        cost = slippage.slip(sale, target)
        table = slippage.charge(by_symbol[sale.symbol], sale)
        measured[whose].append((cost, table))
        if cost > slippage.G2_COST_LIMIT * table:
            named.append(
                f"stop sold dear: order {sale.order_id}, {sale.symbol} at {sale.price} on "
                f"{sale.day} against {target}, cost {cost:.4%} table {table:.4%}"
            )
    for whose, pairs in measured.items():
        mean = "mean cost not known"
        if pairs:
            cost = sum((c for c, _ in pairs), Decimal(0)) / len(pairs)
            table = sum((t for _, t in pairs), Decimal(0)) / len(pairs)
            mean = f"mean cost {cost:.4%} table {table:.4%}"
        named.append(
            f"stop sales, {whose}: {len(pairs)} measured, {mean}, {waiting[whose]} waiting"
        )
    return named
