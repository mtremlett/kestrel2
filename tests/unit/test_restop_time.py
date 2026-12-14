"""The stop pass is given a share of the step's time and names the lines it did not reach."""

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


def test_a_pass_over_more_silent_lines_than_its_time_allows_ends_in_its_share_and_names_those_not_reached(  # noqa: E501
    tmp_path: Path,
) -> None:
    """Each answer is a refusal after 100 s of the pass's 300 s: three lines are asked, the other
    three are named as not reached, and the next step asks those first."""
    names = "ABCDEF"
    rows = [Fill(f"x-{n}", f"d-rule-{n}", n, 5, Decimal(10), DAY) for n in names]
    keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, rows)])
    now, asked = [0.0], list[str]()

    def ask(symbol: str, *_: object) -> None:
        asked.append(symbol)
        now[0] += 100
        raise ConnectionError("slow refusal")

    broker = Mock(restop=ask)
    broker.sides.return_value = [[(n, 5) for n in names], []]
    lines = [Line(n, "LSE", "GBP", 1) for n in names]
    flat = {line: [Bar(DAY, *(Decimal(10),) * 4, 10**7)] for line in lines}
    answers = list[book.Sent]()
    restop.move(tmp_path, broker, flat, None, None, answers, clock=lambda: now[0])
    assert len(asked) == 3, f"the pass ends in its share: {asked}"
    said = {s.order_id: str(s.reason) for s in answers}
    left = [k for k, v in said.items() if "not asked, the broker silent" in v]
    assert len(left) == 3, said
    marked = {k for k in book.levels(tmp_path) if k.endswith(restop.NOT_ASKED_MARK)}
    assert marked == {k.replace("-stop", restop.NOT_ASKED_MARK) for k in left}
    asked.clear()
    now[0] = 0.0
    restop.move(tmp_path, broker, flat, None, None, [], clock=lambda: now[0])
    assert {f"d-rule-{a}-stop" for a in asked[:3]} == set(left), asked
