"""The kinds of a quality finding: what is asked, told or waited on is read from the kind."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
import test_quality as tq

from desk import backfill, bars, quality, quality_kinds
from desk.lines import LINES, STUDIED
from desk.quality_kinds import TREAT, Finding, Kind
from desk.store import Bar

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
LATER = NOW + timedelta(hours=1)
MISLEADING = "holds no bar; in its venue's feed; data quality UNKNOWN: broker unreachable"


def test_every_kind_of_finding_says_by_its_kind_whether_it_is_asked_told_or_waited_on() -> None:
    assert set(TREAT) == set(Kind)  # one row for every kind, and no other
    asked = {Kind.GAP, Kind.STALE, Kind.OUTAGE}
    for kind in Kind:
        said = Finding(MISLEADING, kind)  # words that read as other kinds change nothing
        assert quality._wants(said) is (kind in asked)
        assert quality.quiet(said) is (kind is Kind.BROKER_RESTART)
        if kind is Kind.FRESH:
            with pytest.raises(ValueError, match="names no worst"):
                quality.woken(said, frozenset())
            continue
        label = TREAT[kind].label
        assert quality.woken(said, frozenset()) == (label, "opus")
        assert quality.woken(said, frozenset({label})) == (label, "sonnet")
        told = quality.alarm(None, None, False, said, NOW)
        assert (told[2] is None) is (kind is Kind.BROKER_RESTART)
        if told[2]:
            assert told == (NOW, NOW, f"data quality RED: {MISLEADING}")
            assert quality.alarm(NOW, NOW, False, said, LATER)[2] == (
                f"data quality still RED: {MISLEADING}"
            )


def test_the_kind_of_a_finding_is_answered_to_the_job_that_asks_it_for_every_kind() -> None:
    for kind in Kind:  # the job calls `quality.kind(finding)`; the words never change the answer
        assert quality.kind(Finding(MISLEADING, kind)) == TREAT[kind].label


def test_every_kind_of_cell_the_hover_names_says_once_whether_it_is_pulled_and_whether_it_alarms(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(backfill, "_broker", lambda _h, _n: None)
    for kind in Kind:
        said = Finding(MISLEADING, kind)
        monkeypatch.setattr(quality, "monitor", lambda *_a, held=said, **_k: held)
        assert quality.run(tmp_path, NOW) == (0 if kind in (Kind.FRESH, Kind.NO_TRADE) else 1)


def test_a_studied_line_no_source_prices_is_named_apart_and_a_traded_one_still_turns_the_light_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    #: his named lines are all watched now (14 Dec): a studied-only line is one watched lacks
    monkeypatch.setattr(quality_kinds, "WATCHED", ())
    path, day = tmp_path / "live.db", date(2026, 11, 9)
    ai3, spy = STUDIED[0], next(line for line in LINES if line.symbol == "SPY")
    price = Decimal(600)
    for line in (ai3, spy):
        with bars.writing(path, bars.Source.IBKR) as held:
            held.days(line, [Bar(day, price, price + 1, price - 1, price, 1000)])
    now = datetime(2026, 11, 17, tzinfo=UTC)  # five LSE sessions after the last bar
    said, ok = quality.hover({"live": path}, [ai3], now)
    assert ok and said.kind is Kind.FRESH and "AI3 studied only, no source priced it since" in said
    assert "2026-11-09" in said and "worst none" in said
    traded, red = quality.hover({"live": path}, [spy], now)
    assert not red and traded.kind is not Kind.FRESH and "studied only" not in traded
    near = datetime(2026, 11, 11, tzinfo=UTC)  # two sessions silent: still on the light
    assert "studied only" not in quality.hover({"live": path}, [ai3], near)[0]


def test_a_daily_bar_moved_off_ibkr_is_a_fault_and_the_brokers_value_written_back_clears_it(
    tmp_path: Path,
) -> None:
    path, day = tq.seeded(tmp_path, set()), tq.DAYS[3]
    history = tmp_path / bars.HISTORY
    with closing(sqlite3.connect(history)) as raw, raw:  # the old writer's relabel (27 Nov)
        raw.execute(
            "INSERT INTO correction SELECT *, 'archive' FROM bar WHERE symbol = ? AND at = ?",
            ("SPY", day.toordinal()),
        )
        raw.execute(
            "UPDATE bar SET source = 'archive', volume = 7 WHERE symbol = ? AND at = ?",
            ("SPY", day.toordinal()),
        )
    assert (
        quality.cell(path, tq.SPY, "daily", tq.NOW) == "1 days moved off IBKR, the first 2026-11-12"
    )
    assert (found := quality.cell(path, tq.SPY, "daily", tq.NOW)) and found.kind is Kind.FAULT
    assert not quality.hover({"live": path}, [tq.SPY], tq.NOW)[1]
    with bars.writing(path, bars.Source.IBKR) as held:  # the broker's value, through the writer
        held.days(tq.SPY, [tq.bar(day)])
    assert quality.cell(path, tq.SPY, "daily", tq.NOW) is None
    with closing(sqlite3.connect(history)) as raw:
        kept = raw.execute("SELECT volume, source, replaced_by FROM correction").fetchall()
    assert kept == [(1000, "IBKR paper", "archive"), (7, "archive", "IBKR paper")]  # none deleted
