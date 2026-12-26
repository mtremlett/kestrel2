"""The quality monitor's verdict on one cell: a weekly bar's age; a NO TRADE cell green only
beside a fresh line of its venue."""

from datetime import UTC, date, datetime, time
from decimal import Decimal
from pathlib import Path

import pytest

from desk import backfill, bars, quality
from desk.lines import LINES
from desk.quality_kinds import Finding, Kind
from desk.spans import Timed

SPY, ISF = (next(line for line in LINES if line.symbol == s) for s in ("SPY", "ISF"))
TODAY = date(2026, 11, 17)
NOW = datetime.combine(TODAY, time(), UTC)
P = Decimal(600)


def test_a_weekly_bar_is_fresh_for_the_last_full_week_and_stale_after_a_fortnight_never_no_trade(
    tmp_path: Path,
) -> None:
    mondays = (date(2026, 11, 2), date(2026, 11, 9), date(2026, 11, 16))
    for monday, why in zip(
        mondays, ("newest 2026-11-02, last session 2026-11-09", None, None), strict=True
    ):
        path = tmp_path / str(monday) / bars.LIVE
        at = datetime.combine(monday, time(), UTC)
        with bars.writing(path, bars.Source.IBKR) as held:
            held.timed(SPY, "1wk", [Timed("1wk", at, P, P, P, P, 5)])
        for line, span in ((SPY, "1wk"), (ISF, "1h")):  # a week, and a cell holding no bar,
            backfill.keep_cell_empty(path, line, span, backfill.PULL_SOURCES, TODAY)  # never
        assert quality.cell(path, SPY, "1wk", NOW) == why  # NO TRADE, every source empty
        assert getattr(quality.cell(path, ISF, "1h", NOW), "kind", None) is Kind.GAP


def test_a_no_trade_cell_counts_green_in_the_table_and_hover_and_a_stale_one_red(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name, rows in (("_units", ""), ("_leaps", ""), ("register", ("", []))):  # the store's
        monkeypatch.setattr(quality, name, lambda *_a, held=rows: held)  # own rows, not judged
    for kind, green in ((Kind.NO_TRADE, True), (Kind.STALE, False)):
        cells = [quality.Judged("hot", SPY, "1h", Finding("newest 2026-11-13", kind))]
        monkeypatch.setattr(quality, "judged", lambda *_a, held=cells: held)
        said, ok = quality.hover({}, [], NOW)
        assert ok is green and ("100% fresh" in said) is green
        shown = quality.table({"hot": Path()}, [], NOW)
        assert ("hot/1h: 100% fresh" in shown and "hot golden: green" in shown) is green


def test_a_stale_hourly_span_is_filled_then_judged_fresh(tmp_path: Path) -> None:
    path, one = tmp_path / bars.LIVE, Decimal(600)
    old, new = datetime(2026, 11, 10, 15, tzinfo=UTC), datetime(2026, 11, 16, 15, tzinfo=UTC)
    with bars.writing(path, bars.Source.IBKR) as held:
        held.timed(ISF, "1h", [Timed("1h", old, one, one, one, one, 5)])
    assert "newest 2026-11-10" in str(quality.cell(path, ISF, "1h", NOW))

    def pull(_line: object, _span: str) -> list[Timed]:
        return [Timed("1h", new, one, one, one, one, 5)]

    wrote = quality.fill_cells(path, [ISF], ((bars.Source.IBKR, pull),), NOW)
    assert any(w.startswith("ISF/1h:") for w in wrote)
    assert quality.cell(path, ISF, "1h", NOW) is None
