"""RB-1181: the night's source count says what of the last thirty sessions is still to be asked."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import bars, fallbacks, venues
from desk.lines import Line
from desk.store import Bar
from lab import source_audit

DAY = date(2026, 11, 14)


def test_the_count_says_the_free_bars_of_the_last_thirty_sessions_with_no_refusal(
    tmp_path: Path,
) -> None:
    path = tmp_path / bars.LIVE
    sessions = venues.sessions("US", DAY - timedelta(90), DAY - timedelta(1))
    lines = tuple(Line(name, "US", "USD", 1) for name in ("AAA", "BBB", "CCC"))
    free = {"AAA": sessions[-30], "BBB": sessions[-10], "CCC": sessions[-31]}
    price = Decimal(10)
    for line in lines:
        for day in sessions[-35:]:
            source = bars.Source.ARCHIVE if day == free[line.symbol] else bars.Source.IBKR
            source = bars.Source.IBKR_STORE if day == sessions[-5] else source  # the broker's too
            with bars.writing(path, source) as opened:
                opened.days(line, [Bar(day, price, price, price, price, 100)])
    fallbacks.keep(path, lines[1], free["BBB"], bars.Source.ARCHIVE, ["ibkr: no such line"])
    said = source_audit.audit(path, DAY, lines)[1]
    assert "US last 30 sessions: 1 free bars with no refusal on record, on 1 lines" in said, said
