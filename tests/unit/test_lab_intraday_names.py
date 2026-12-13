"""A cell takes an intraday rule's name on an intraday span, and only there."""

from __future__ import annotations

from datetime import date

import pytest

from desk.lines import LINES
from desk.spans import DAILY, FIVE
from lab import intraday
from lab.cell import Cell
from lab.intraday_names import INTRADAY_NAMES

LINE = LINES[0]
DAY = date(2024, 1, 2)


def test_a_cell_takes_an_intraday_rules_name_on_an_intraday_span_and_only_there() -> None:
    assert set(intraday.RULES) == set(INTRADAY_NAMES)
    for name in INTRADAY_NAMES:
        assert Cell(name, LINE, DAY, DAY, span=FIVE).strategy == name
        with pytest.raises(ValueError):
            Cell(name, LINE, DAY, DAY, span=DAILY)
    with pytest.raises(ValueError):
        Cell("made_up_rule", LINE, DAY, DAY, span=FIVE)
