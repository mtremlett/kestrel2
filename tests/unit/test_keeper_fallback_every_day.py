"""RB-1181: every daily bar the keeper takes from the free archive keeps the broker's words."""

from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import archive, bars, fallbacks, keeper, venues
from desk.lines import LINES, Line
from desk.store import Answer, Bar, Refused

NOW = datetime(2026, 11, 16, 21, 45, tzinfo=UTC)
WHY = "no market data permission"


def _bars(line: Line, day: date) -> tuple[Bar, ...]:
    days = venues.sessions(line.venue, date(2026, 11, 2), day - timedelta(1))
    prices = [Decimal(100 + n % 5) for n in range(len(days))]
    return tuple(
        Bar(d, p, p + 1, p - 1, p, 1000 + n)
        for n, (d, p) in enumerate(zip(days, prices, strict=False))
    )


def _refused(lines: Sequence[Line], _day: date) -> dict[Line, Answer]:
    return {line: Refused(WHY) for line in lines}


def test_every_day_the_keeper_takes_from_the_archive_keeps_the_brokers_words(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    one = LINES[0]
    monkeypatch.setattr(keeper, "POLLED_LINES", (one,))
    monkeypatch.setattr(keeper, "TRADED", (one,))
    monkeypatch.setattr(
        archive, "gather", lambda asked, day, _: {ln: _bars(ln, day) for ln in asked}
    )
    keeper.main(tmp_path, NOW, [], _refused)
    hot = tmp_path / keeper.HOT
    free = {d for d, source in bars.by_day(hot, one).items() if source is not bars.Source.IBKR}
    kept = [r for r in fallbacks.read(hot) if r["symbol"] == one.symbol]
    assert len(free) > 1
    assert {date.fromisoformat(r["day"]) for r in kept} == free
    assert all(r["why"] == [f"ibkr: {WHY}"] for r in kept)
