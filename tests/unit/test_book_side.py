"""book.side: each side counts its own shares of a line two sides hold (zoo-own-side-counts)."""

from __future__ import annotations

from dataclasses import astuple
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book, book_parts
from desk.broker import Fill

DESK, ZOO, MON = "20251110-rule-A", "20251110-zoo_a-A-0800B", date(2025, 11, 10)


def test_a_line_held_by_the_desk_and_the_zoo_counts_each_sides_own_shares(tmp_path: Path) -> None:
    """The desk's ten and the zoo's one of A are each side's own, never the opening buy's side
    for all eleven; a stop's sale comes off the side that left it (its buy's id), and go flat,
    under the desk's id, sells what the desk holds first and then the zoo's. A stranger's shares
    are on their own id's side, the desk's; shares no fill names are the desk's."""
    steps = [(DESK, 10), (ZOO, 1), (f"{DESK}-stop", -4), (f"{ZOO}-stop", -1), (ZOO, 1)]
    steps += [("20251111-stranger-A", 2), ("20251111-goflat-A", -9)]
    seen, ledger = [], []
    for n, (order_id, shares) in enumerate(steps):
        ledger.append(Fill(f"x{n}", order_id, "A", shares, Decimal(5), MON))
        book_parts.keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, ledger)])
        held = book.positions(tmp_path)
        seen.append([book.side(tmp_path, held, oid).get("A", 0) for oid in (DESK, ZOO)])
    assert seen == [[10, 0], [10, 1], [6, 1], [6, 0], [6, 1], [8, 1], [0, 0]]
    assert [book.side(tmp_path, {"B": 3}, oid) for oid in (DESK, ZOO)] == [{"B": 3}, {}]
