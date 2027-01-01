"""pnl: lines with no fresh price this hour are told once, in one notice."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from desk import bars, pnl
from desk.lines import LINES, YARDSTICK
from desk.pnl import Mood
from desk.spans import Five

NOW, FRI = datetime(2026, 11, 16, 14, tzinfo=UTC), date(2026, 11, 13)


def _said(last: dict[str, str]) -> list[str]:
    closes = {"VUAG": Decimal(100), "EQQQ": Decimal(300)}
    now = {symbol: Decimal(price) for symbol, price in last.items()}
    held = {"VUAG": 10, "EQQQ": 4}
    return pnl.report(
        NOW, FRI, LINES, held, [], closes, now, {}, Decimal(1000), Mood.TRADING
    ).splitlines()


def test_lines_with_no_fresh_price_are_told_once_in_one_notice() -> None:
    notices = [line for line in _said({}) if "no fresh price" in line.lower()]
    assert len(notices) == 1, notices
    assert all(word in notices[0] for word in ("VUAG", "EQQQ", "market", "Fri close"))
    priced = _said({"VUAG": "101", "EQQQ": "297"})
    assert not [line for line in priced if "no fresh price" in line.lower()]


def test_each_bar_span_late_or_missing_is_named_and_one_on_time_is_not(tmp_path: Path) -> None:
    newest = {1: NOW - timedelta(minutes=7), 5: None, 60: NOW - timedelta(minutes=30)}
    said = pnl.late_spans(NOW, newest, shut=False)
    assert len(said) == 2, said
    assert any("1m" in s and "late" in s and "7 min" in s for s in said), said
    assert any("5m" in s and "missing" in s for s in said), said
    assert not any("1h" in s for s in said), said
    assert pnl.late_spans(NOW, newest, shut=True) == []
    d = Decimal(100)
    five = Five(NOW - timedelta(minutes=5), d, d, d, d, 1)
    bars.keep(tmp_path / "hot", {YARDSTICK: [five]}, bars.Source.IBKR)
    for at, missing in ((NOW, 2), (NOW - timedelta(days=1), 0)):  # a Monday, then a Sunday
        told = pnl.spans_told(tmp_path / "hot", [YARDSTICK], at)
        assert told.count("bars missing") == missing and "5m bars" not in told, told


def test_a_bar_is_late_only_from_when_it_closed_and_a_stopped_span_is_still_named() -> None:
    def said(*ages: int) -> list[str]:
        newest = {
            w: NOW - timedelta(minutes=a, seconds=20)
            for w, a in zip((1, 5, 60), ages, strict=False)
        }
        return pnl.late_spans(NOW, newest, shut=False)

    assert said(2, 10, 124) == []
    late = said(4, 16, 181)
    assert len(late) == 3, late
    for line, span, age in zip(
        late, ("1m", "5m", "1h"), ("4 min", "16 min", "181 min"), strict=False
    ):
        assert span in line and "late" in line and age in line, late
