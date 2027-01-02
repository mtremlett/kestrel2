"""book: a line's open risk counts each held share from its own price, never the newest's alone."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book_parts2
from desk.broker import Fill
from desk.lines import TRADED, Line
from desk.orders import Order

LINE = next(line for line in TRADED if line.currency == "GBP" and line.leverage == 1)
OTHER = Line("A", "LSE", "GBP", 1)
MON = date(2025, 11, 10)
OWN, STRANGER = ("20251107-rule-H", 10, 50, 45), "20251110-stranger-H"
FLAT = ("20251110-goflat-H", -10, 50, None)


def _risk(root: Path, *steps: tuple[str, int, int, int | None]) -> Decimal:
    """The pounds the gate is told are at risk on the line after the fills: each its order, its
    shares, its price and the stop kept for it, if any."""
    root.mkdir()
    for order_id, shares, price, stop in steps:
        if stop is not None:
            bought = Order(order_id, LINE, shares, *map(Decimal, (price, 1, stop)))
            book_parts2.rest(root, bought)
        fill = Fill(f"x-{order_id}", order_id, LINE.symbol, shares, Decimal(price), MON)
        book_parts2._record(root, [fill])
    held = {LINE.symbol: sum(shares for _, shares, _, _ in steps)}
    order = Order("20251110-rule-A", OTHER, 1, *map(Decimal, (50, 1, 45)))
    risk = book_parts2.at_risk(root, held, order, lambda _: "desk")
    assert risk is not None
    pounds = risk[LINE.symbol]
    assert isinstance(pounds, Decimal), pounds
    return pounds


def test_open_risk_counts_each_held_share_from_its_own_price(tmp_path: Path) -> None:
    alone = _risk(tmp_path / "alone", OWN)
    assert alone == 50
    cheaper = _risk(tmp_path / "cheaper", OWN, (STRANGER, 2, 46, 45))
    assert cheaper == 52, "the desk's ten were counted from the stranger's price"
    assert _risk(tmp_path / "bare", OWN, (STRANGER, 2, 3, None)) >= alone
    assert _risk(tmp_path / "dearer", OWN, (STRANGER, 2, 60, 45)) == 180, "a count came down"
    again = _risk(tmp_path / "again", OWN, ("20251110-rule-H", 10, 40, 36))
    assert again == 180, "the first buy's shares were not counted down to the stop that now rests"
    raised = _risk(tmp_path / "raised", OWN, (STRANGER, 2, 60, 58))
    assert raised == 24, "shares bought under the line's one stop were counted to an older one"
    part = _risk(tmp_path / "part", OWN, (STRANGER, 2, 46, 45), ("20251110-goflat-H", -2, 46, None))
    assert part == 50, "which shares were sold is not known: the dearest are still held"
    rebought = _risk(tmp_path / "flat", OWN, FLAT, ("20251110-rule-H2", 10, 40, 36))
    assert rebought == 40, "shares all sold before were taken as still held"
    unbought = _risk(tmp_path / "unbought", ("20251110-goflat-H", -2, 50, None), OWN)
    assert unbought == 40, "a sale with no buy of the desk's open ended the count"
