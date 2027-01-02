"""The research list's last thirty days of free prices, asked of the broker again (RB-1181)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import bars, fallbacks, history
from desk.bars import Source
from desk.lines import POLLED_LINES
from desk.store import Bar, Refused
from lab import source_audit
from lab.universe import UNIVERSE

DAY = date(2026, 12, 28)
NOW = datetime(2026, 12, 30, 12, tzinfo=UTC)


def _bar(close: str) -> Bar:
    price = Decimal(close)
    return Bar(DAY, price, price + 1, price - 1, price, 1000)


def test_the_research_lists_last_thirty_free_days_are_asked_of_the_broker_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    unwatched = [
        x for x in UNIVERSE if x.venue == "US" and not x.adjusted and x not in POLLED_LINES
    ]
    given, refused = unwatched[:2]
    path = tmp_path / bars.LIVE
    with bars.writing(path, Source.BACKFILL) as free:
        for line in (given, refused):
            free.days(line, [_bar("50")])
    asked: list[str] = []

    def gather(lines: Any, *_: Any) -> dict[Any, Any]:
        asked.extend(line.symbol for line in lines)
        no = Refused("the broker's 162: no data")
        return {line: (_bar("50.5"),) if line == given else no for line in lines}

    monkeypatch.setattr(history, "gather", gather)
    monkeypatch.setattr(history, "priced", lambda _home, _now, got, _door: got)

    assert source_audit.main(tmp_path, NOW, ["AGAIN"]) == 1, "a day not given is said"

    assert sorted(asked) == sorted([given.symbol, refused.symbol])
    assert bars.by_day(path, given)[DAY] == Source.IBKR
    assert bars.by_day(path, refused)[DAY] == Source.BACKFILL
    assert any(
        row["symbol"] == refused.symbol and "162" in " ".join(row["why"])
        for row in fallbacks.read(path)
    )
    asked.clear()
    assert source_audit.main(tmp_path, NOW, ["AGAIN"]) == 0
    assert asked == [], "nothing already settled is asked again"
