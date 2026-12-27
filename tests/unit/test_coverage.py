"""The coverage contract: sessions against twice the longest lookback, parked lines score nothing,
the desk's score is the mean, the parked share is capped, and a line short at the broker counts
the sessions its second source filled."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from desk import bars, coverage, quality, venues
from desk.lines import LINES
from desk.store import Bar


def test_enough_history_is_twice_the_longest_lookback_and_parked_scores_nothing() -> None:
    held = {"AAA": coverage.NEED, "BBB": coverage.NEED - 1, "CCC": coverage.A_GATE * 2, "DDD": 900}
    got = {c.symbol: c for c in coverage.measure(held, {"DDD"})}
    assert [got[s].enough for s in held] == [True, False, True, False]
    assert got["CCC"].score == 1 and got["DDD"].score == 0
    assert got["AAA"].score == Decimal(coverage.NEED) / coverage.A_GATE


def test_desk_score_is_the_mean_and_the_parked_cap_binds() -> None:
    held = {f"L{n}": coverage.A_GATE for n in range(10)}
    lines = coverage.measure(held, {"L0"})
    assert coverage.desk_score(lines) == Decimal("0.9")
    assert coverage.desk_score(()) == 0
    assert coverage.parked_within_cap(held, {"L0"})
    assert not coverage.parked_within_cap(held, {"L0", "L1"})


def test_the_lookback_is_the_longest_setting_the_grid_may_try() -> None:
    assert coverage.LOOKBACK == 250 and coverage.NEED == 500


def test_a_line_short_in_the_store_is_covered_from_the_second_source(tmp_path: Path) -> None:
    spy = next(line for line in LINES if line.symbol == "SPY")
    days = venues.sessions(spy.venue, date(2024, 1, 2), date(2026, 11, 16))[-coverage.NEED :]
    price = Decimal(600)
    path, flat = tmp_path / bars.LIVE, [Bar(d, price, price, price, price, 1000) for d in days]
    with bars.writing(path, bars.Source.IBKR) as held:
        held.days(spy, flat[-20:])  # the broker holds the last twenty sessions alone
    assert quality.covered(path, [spy], datetime(2026, 11, 17, tzinfo=UTC))[0] == "coverage 0.02"
    with bars.writing(path, bars.Source.BACKFILL) as held:
        assert held.days(spy, flat) == coverage.NEED - 20  # the second source fills empty days only
    assert bars.sources(path, spy, bars.DAILY) == {bars.Source.IBKR: 20, bars.Source.BACKFILL: 480}
    said = quality.covered(path, [spy], datetime(2026, 11, 17, tzinfo=UTC))
    assert said == (f"coverage {Decimal(coverage.NEED) / coverage.A_GATE:.2f}", True)


def test_every_gap_is_named_by_ticker_and_timeframe_and_a_whole_line_is_named_nowhere() -> None:
    since, until = date(2016, 1, 4), date(2026, 12, 24)
    held = {
        "IEF": {"1d": (date(2006, 1, 3), until), "5m": (date(2026, 1, 5), date(2026, 12, 18))},
        "SPY": {s: (since, until) for s in ("1m", "5m", "1d")},
    }
    got = coverage.gaps(held, ("1m", "5m", "1d"), since, until)
    assert [(g.symbol, g.span, g.what) for g in got] == [
        ("IEF", "1m", "none held"),
        ("IEF", "5m", "starts 2026-01-05"),
        ("IEF", "5m", "ends 2026-12-18"),
    ]
