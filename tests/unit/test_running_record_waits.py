"""The day's record waits for every market's closes."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from test_running import MON, SHUT, WEEK, _desk

from desk import running, running_notes
from desk.running_notes import Saved


@pytest.mark.parametrize("late", ["US", "LSE"])
def test_the_days_record_waits_while_one_market_is_not_readied(tmp_path: Path, late: str) -> None:
    """The real price door parks a market that is not readied and raises nothing: a record made
    then withholds its profit, is never made again, and costs a clean day. It waits, said once."""
    desk, _ = _desk(tmp_path, IITU=WEEK, VUAG=WEEK, AAPL=WEEK)
    whole, ready = desk.held, [False]

    def door(day: date) -> Saved:
        lines, parked = whole(day)
        if ready[0] or day <= MON.date():
            return lines, parked
        out = {line.symbol for line in lines if line.venue == late}
        return {k: v for k, v in lines.items() if k.venue != late}, {*parked, *out}

    desk = replace(desk, held=door)
    assert running._owed(desk, SHUT) == [], "the record is owed on one market's closes alone"
    (told,) = (n for n in running_notes.notes(tmp_path) if "not readied" in n.what)
    assert "record waits" in told.words
    ready[0] = True
    assert running._owed(desk, SHUT) == [MON.date()]
