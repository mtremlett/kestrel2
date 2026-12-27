"""The day's list of holdings whose stop was lost, and the five's that never had one (RB-539)."""

from dataclasses import astuple
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book, book_parts, day_parts, halt
from desk.broker import Fill
from desk.strategy import STRATEGIES

DAY = date(2026, 12, 29)


def _listed(root: Path, order: str, level: Decimal | None) -> bool:
    """Whether a holding of three shares under no stop at the broker is put on the day's list."""
    root.mkdir()
    fills = [Fill("x-1", order, "A", 3, Decimal(10), DAY)]
    book_parts.keep(root / book.LEDGER, [book.COLUMNS, *map(astuple, fills)])
    kept = [(f"{order}-stop", level)] if level else []
    book_parts.keep(root / book.STOPS, [book.LEVELS, *kept])
    day_parts._bare(root, DAY, {"A": 3}, set(), [book.Difference("A", 0, 3)])
    return bool(halt.morning(root, DAY)[halt.Blocker.BOOK])


@pytest.mark.parametrize("level", [None, Decimal(9)])
def test_a_holding_of_the_five_bought_with_no_stop_is_not_listed_bare(
    tmp_path: Path, level: Decimal | None
) -> None:
    """One of the five with no level kept never had a stop; with one kept, it lost it."""
    for rule in sorted(STRATEGIES):
        assert _listed(tmp_path / rule, f"20261229-{rule}-A", level) is (level is not None), rule
    assert _listed(tmp_path / "zoo", "20261229-zoo_rsi2-A", level)
