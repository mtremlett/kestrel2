"""The quality monitor's NO TRADE verdict: every source answered empty."""

from datetime import UTC, date, datetime, time
from decimal import Decimal
from pathlib import Path

from desk import backfill, bars, quality
from desk.lines import LINES
from desk.quality_kinds import TREAT, Kind
from desk.spans import Timed

ISF = next(line for line in LINES if line.symbol == "ISF")
TODAY = date(2026, 11, 17)
NOW = datetime.combine(TODAY, time(), UTC)
P = Decimal(600)


def test_a_session_every_source_answered_empty_is_no_trade_and_one_source_missing_stays_stale(
    tmp_path: Path,
) -> None:
    old, found = [Timed("1h", datetime(2026, 11, 13, 15, tzinfo=UTC), P, P, P, P, 5)], []
    for sources in (backfill.PULL_SOURCES, (bars.Source.BACKFILL,)):
        path = tmp_path / str(len(sources)) / bars.LIVE
        with bars.writing(path, bars.Source.IBKR) as held:
            held.timed(ISF, "1h", old)
        backfill.keep_cell_empty(path, ISF, "1h", sources, TODAY)
        assert getattr(quality.behind(path, ISF, "1h", NOW), "kind", None) is Kind.STALE
        found.append(quality.cell(path, ISF, "1h", NOW))
    every, short = found
    assert every is not None and "NO TRADE" in every and TREAT[every.kind].green
    assert all(s.value in every for s in backfill.PULL_SOURCES) and str(TODAY) in every
    assert short is not None and short.kind is Kind.STALE
