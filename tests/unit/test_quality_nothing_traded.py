"""A price cell no trade could have filled is told as no trade, never as a stale feed (RB-947)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from desk import bars, quality
from desk.lines import POLLED_LINES, TRADED, Line
from desk.quality_kinds import GOLDEN, Kind
from desk.spans import Timed
from desk.store_parts import Bar

EVE, BEFORE = date(2026, 12, 24), date(2026, 12, 23)
HOLIDAY = datetime(2026, 12, 28, 12, tzinfo=UTC)  #: London is shut; its last session was the 24th
ONE = Decimal(600)
LONDON = [x for x in POLLED_LINES if x.venue == "LSE" and x.symbol not in GOLDEN]
MINE = next(x for x in LONDON if x in TRADED)
STUDIED = next(x for x in LONDON if x not in TRADED)


def _bar(span: str, day: date, hour: int, minute: int = 0) -> Timed:
    """One made-up bar of a span."""
    at = datetime(day.year, day.month, day.day, hour, minute, tzinfo=UTC)
    return Timed(span, at, ONE, ONE, ONE, ONE, 5)


def _kind(path: Path, line: Line, span: str) -> Kind | None:
    return getattr(quality.cell(path, line, span, HOLIDAY), "kind", None)


def _day(path: Path, line: Line, volume: int, source: bars.Source) -> Path:
    """The line's quarter hours to the 23rd, and its daily bar of the 24th with this volume."""
    path.parent.mkdir(parents=True)
    with bars.writing(path, bars.Source.IBKR) as held:
        held.timed(line, "15m", [_bar("15m", BEFORE, 10)])
        held.daily(line, [Bar(BEFORE, ONE, ONE, ONE, ONE, 144)])
    with bars.writing(path, source) as held:
        held.days(line, [Bar(EVE, ONE, ONE, ONE, ONE, volume)])
    return path


def test_a_day_with_no_share_traded_and_an_hour_no_two_halves_make_are_not_stale(
    tmp_path: Path,
) -> None:
    """The broker's own bar of the 24th says no share changed hands, so no quarter hour of it is
    owed, for a line the desk trades too. A share traded, or an archive's word, proves nothing."""
    ibkr, archive = bars.Source.IBKR, bars.Source.BACKFILL
    for n, line in enumerate((MINE, STUDIED)):
        assert _kind(_day(tmp_path / f"{n}a" / bars.LIVE, line, 0, ibkr), line, "15m") is (
            Kind.NO_TRADE
        ), line.symbol
        assert _kind(_day(tmp_path / f"{n}b" / bars.LIVE, line, 1, ibkr), line, "15m") is Kind.STALE
        assert (
            _kind(_day(tmp_path / f"{n}c" / bars.LIVE, line, 0, archive), line, "15m") is Kind.STALE
        )
    for halves, stale in (((12,),), False), (((10,), (10, 30)), True):
        path = tmp_path / f"hour{stale}" / bars.LIVE
        path.parent.mkdir()
        with bars.writing(path, ibkr) as held:
            held.timed(STUDIED, "1h", [_bar("1h", BEFORE, 10)])
            held.timed(STUDIED, "30m", [_bar("30m", BEFORE, 10), _bar("30m", BEFORE, 10, 30)])
            held.timed(STUDIED, "30m", [_bar("30m", EVE, *at) for at in halves])
        said = quality.behind(path, STUDIED, "1h", HOLIDAY)
        assert (said is not None) is stale, f"half hours at {halves}: {said}"
