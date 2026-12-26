"""RB-947: a line that did not trade is told from an outage and never greens a traded line."""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from decimal import Decimal
from pathlib import Path

from desk import backfill, bars, quality
from desk.lines import POLLED_LINES, TRADED, Line
from desk.quality_kinds import TREAT, Kind
from desk.spans import Timed

TODAY = date(2026, 11, 17)
NOW = datetime.combine(TODAY, time(), UTC)
ONE = Decimal(600)
TRADED_NAMES = {line.symbol for line in TRADED}
LONDON = [line for line in POLLED_LINES if line.venue == "LSE"]
STUDIED = next(line for line in LONDON if line.symbol not in TRADED_NAMES)
ISF = next(line for line in LONDON if line.symbol == "ISF")
OTHER = next(line for line in LONDON if line.symbol not in TRADED_NAMES | {STUDIED.symbol})


def _hour(at: datetime) -> list[Timed]:
    return [Timed("1h", at, ONE, ONE, ONE, ONE, 5)]


def _store(tmp: Path, line: Line, other_holds: bool, sources: tuple[bars.Source, ...]) -> Path:
    path = tmp / bars.LIVE
    path.parent.mkdir(parents=True, exist_ok=True)
    with bars.writing(path, bars.Source.IBKR) as held:
        held.timed(line, "1h", _hour(datetime(2026, 11, 13, 10, tzinfo=UTC)))
        if other_holds:
            held.timed(OTHER, "1h", _hour(datetime(2026, 11, 16, 10, tzinfo=UTC)))
    backfill.keep_cell_empty(path, line, "1h", sources, TODAY)
    return path


def test_no_trade_needs_the_markets_other_bars_of_that_session_and_never_greens_a_traded_line(
    tmp_path: Path,
) -> None:
    every = backfill.PULL_SOURCES
    proved = _store(tmp_path / "proved", STUDIED, True, every)
    said = quality.cell(proved, STUDIED, "1h", NOW)
    assert said is not None and said.kind.name == "NO_TRADE"
    assert TREAT[said.kind].green and str(TODAY) in str(said)
    assert all(source.value in str(said) for source in every)
    for name, line, holds, sources in (
        ("outage", STUDIED, False, every),
        ("one", STUDIED, True, (bars.Source.BACKFILL,)),
        ("traded", ISF, True, every),
    ):
        path = _store(tmp_path / name, line, holds, sources)
        assert getattr(quality.cell(path, line, "1h", NOW), "kind", None) is Kind.STALE, name
        behind = quality.behind(path, line, "1h", NOW)
        assert behind is not None and behind.kind is Kind.STALE  # nothing made fresh
    still = quality.behind(proved, STUDIED, "1h", NOW)
    assert still is not None and still.kind is Kind.STALE
