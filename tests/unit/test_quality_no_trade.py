"""RB-947: a line that did not trade is told from an outage and never greens a traded line."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime, time
from decimal import Decimal
from pathlib import Path

from desk import backfill, bars, quality
from desk.lines import POLLED_LINES, TRADED, Line
from desk.quality_kinds import TREAT, Kind
from desk.spans import Timed
from desk.store import Refused
from desk.store_parts import Bar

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


def _hover_store(tmp: Path, other_holds: bool) -> dict[str, Path]:
    path = _store(tmp, STUDIED, other_holds, backfill.PULL_SOURCES)
    with bars.writing(path, bars.Source.IBKR) as held:
        held.daily(STUDIED, [Bar(date(2026, 11, 16), ONE, ONE, ONE, ONE, 5)])
    return {"db": path}


def _row(paths: dict[str, Path]) -> str:
    rows = quality.table(paths, [STUDIED], NOW).splitlines()
    return next(row for row in rows if row.startswith("db/1h:"))


def test_a_no_trade_cell_counts_fresh_in_the_table_and_the_light_and_a_stale_one_a_fault(
    tmp_path: Path,
) -> None:
    proved = _hover_store(tmp_path / "proved", True)
    row, (light, _) = _row(proved), quality.hover(proved, [STUDIED], NOW)
    assert row.startswith("db/1h: 100% fresh, 0 faults, 0 gaps") and "1 no trade" in row, row
    assert "1 no trade" in light and "db/1h" not in light, light
    outage = _hover_store(tmp_path / "outage", False)
    row, (light, _) = _row(outage), quality.hover(outage, [STUDIED], NOW)
    assert row.startswith("db/1h: 0% fresh, 1 faults, 0 gaps") and "no trade" not in row, row
    assert "stale spans db/1h" in light and "no trade" not in light, light


def _quarter(at: datetime) -> list[Timed]:
    """One made-up quarter-hour bar."""
    return [Timed("15m", at, ONE, ONE, ONE, ONE, 5)]


def test_a_line_every_source_answered_without_the_days_bar_is_no_trade_until_a_newer_session_ends(
    tmp_path: Path,
) -> None:
    """RB-947: asked on Christmas Eve's night, both sources give the line's older bars and none of
    that session, while another London line traded in it. It stays no trade over the holidays,
    and is stale again once Tuesday's session has ended. A refusal among the answers proves none."""
    older = _quarter(datetime(2026, 12, 23, 10, tzinfo=UTC))
    asked = datetime(2026, 12, 24, 23, 45, tzinfo=UTC)

    def ended(tmp: Path, last: Sequence[Timed] | Refused, other_holds: bool = True) -> Path:
        path = tmp / bars.LIVE
        path.parent.mkdir(parents=True)
        with bars.writing(path, bars.Source.IBKR) as held:
            held.timed(STUDIED, "15m", older)
            if other_holds:
                held.timed(OTHER, "15m", _quarter(datetime(2026, 12, 24, 10, tzinfo=UTC)))
        first, second = backfill.PULL_SOURCES
        pulls = ((first, lambda _line, _span: older), (second, lambda _line, _span: last))
        quality.fill_cells(path, [STUDIED], pulls, asked)
        return path

    def kind(path: Path, now: datetime) -> Kind | None:
        return getattr(quality.cell(path, STUDIED, "15m", now), "kind", None)

    quiet, holiday = ended(tmp_path / "quiet", older), datetime(2026, 12, 28, 12, tzinfo=UTC)
    assert kind(quiet, asked) is Kind.NO_TRADE
    assert kind(quiet, holiday) is Kind.NO_TRADE
    assert kind(quiet, datetime(2026, 12, 29, 20, tzinfo=UTC)) is Kind.STALE
    behind = quality.behind(quiet, STUDIED, "15m", holiday)
    assert behind is not None and behind.kind is Kind.STALE  # nothing made fresh
    refused = ended(tmp_path / "refused", Refused("timed out"))
    assert kind(refused, holiday) is Kind.STALE
    assert kind(ended(tmp_path / "outage", older, False), holiday) is Kind.STALE
