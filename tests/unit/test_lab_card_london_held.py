"""The search job keeps a held London fund off the research list that pays nothing."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars as store
from desk import venues
from desk.lines import POLLED_LINES, TAG
from desk.store import Bar
from lab import grind, history_bars


def test_the_search_job_keeps_a_held_fund_off_the_research_list_that_pays_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its traded prices are its full ones, and a day withdrawn from them leaves both."""
    monkeypatch.setattr(grind, "order", lambda _: ())  # the walk itself has its own tests
    line = next(x for x in POLLED_LINES if x.symbol == "VUAG" and x.venue == "LSE")
    full = replace(line, symbol=line.symbol + TAG, adjusted=True)
    days = venues.sessions("LSE", date(2023, 1, 3), date(2023, 3, 31))
    closes = [Decimal(100 + i) for i in range(len(days))]
    bars = [Bar(day, c, c, c, c, 1000) for day, c in zip(days, closes, strict=True)]
    path = history_bars.database(tmp_path)
    with store.writing(path, store.Source.ARCHIVE) as opened:
        opened.days(line, bars)

    assert grind.main(["0"], {"KESTREL2_DATA": str(tmp_path)}) == 0

    assert history_bars.lines(tmp_path, (full,)) == (full,)
    got = history_bars.Daily(path, sealed=True)(full)
    assert [(bar.day, bar.close) for bar in got] == [(bar.day, bar.close) for bar in bars]

    with store.writing(path) as opened:  # a price judged untrue
        opened.daily(line, [], withdrawn=[days[5]])
    assert grind.main(["0"], {"KESTREL2_DATA": str(tmp_path)}) == 0
    assert days[5] not in [bar.day for bar in history_bars.Daily(path, sealed=True)(full)]
