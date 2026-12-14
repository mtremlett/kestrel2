"""The order the stop pass asks its lines in, when the broker is silent on some of them."""

from __future__ import annotations

from dataclasses import astuple
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

from desk import book, restop
from desk.book_parts import keep
from desk.broker import Fill
from desk.lines import Line
from desk.store import Bar

DAY = date(2026, 12, 10)


def test_a_healthy_stop_behind_two_silent_lines_is_moved_by_the_second_step(
    tmp_path: Path,
) -> None:
    """14 Dec: the broker silent on A and B at every step, C's stop was unmoved after five steps,
    the silent two asked in turn. A silent line goes to the back and the longest-left goes first,
    so C is moved at the pass after it was left unasked twice, and
    two silent lines are still named."""
    names = "ABC"
    rows = [Fill(f"x-{n}", f"d-rule-{n}", n, 5, Decimal(10), DAY) for n in names]
    keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, rows)])

    def ask(symbol: str, *_: object) -> None:
        if symbol != "C":
            raise TimeoutError("timed out")

    broker = Mock(restop=ask)
    broker.sides.return_value = [[(n, 5) for n in names], []]
    lines = [Line(n, "LSE", "GBP", 1) for n in names]
    flat = {line: [Bar(DAY, *(Decimal(10),) * 4, 10**7)] for line in lines}
    steps = []
    for _ in range(3):
        answers = list[book.Sent]()
        steps.append(restop.move(tmp_path, broker, flat, None, None, answers))
    assert (
        "C" in steps[2]
    ), f"the healthy stop is moved by the second step it was left unasked: {steps}"
    said = " ".join(str(s.reason) for s in answers)
    assert "A: its stop not moved" in said and "B: its stop not moved" in said
