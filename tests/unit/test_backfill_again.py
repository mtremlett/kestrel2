"""The last month's free-source days, asked of the broker again (RB-1181)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import backfill, bars, fallbacks, history, keeper
from desk.bars import Source
from desk.lines import LINES
from desk.store import Bar, Refused

SPY = next(line for line in LINES if line.symbol == "SPY")
ISF = next(line for line in LINES if line.symbol == "ISF")
OLD, RECENT, BROKERS = date(2026, 11, 2), date(2026, 12, 28), date(2026, 12, 29)
NOW = datetime(2026, 12, 30, 12, tzinfo=UTC)


def bar(day: date, close: str) -> Bar:
    price = Decimal(close)
    return Bar(day, price, price + 1, price - 1, price, 1000)


def test_the_last_thirty_days_free_prices_are_asked_of_the_broker_once_and_replaced_where_it_gives_them(  # noqa: E501 - the check is named by the card
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / keeper.HOT
    for line, close in ((SPY, "600"), (ISF, "10")):
        with bars.writing(path, Source.BACKFILL) as free:
            free.days(line, [bar(OLD, close), bar(RECENT, close)])
        with bars.writing(path, Source.IBKR) as broker:
            broker.days(line, [bar(BROKERS, close)])
    asked: list[str] = []
    away = [True]

    def gather(lines: Any, *_: Any) -> dict[Any, Any]:
        if away:
            raise OSError("no gateway")
        asked.extend(line.symbol for line in lines)
        no = Refused("the broker's 162: no data")
        return {line: (bar(RECENT, "601"),) if line.symbol == "SPY" else no for line in lines}

    monkeypatch.setattr(history, "gather", gather)
    monkeypatch.setattr(history, "priced", lambda _home, _now, got, _door: got)

    assert backfill.main(tmp_path, NOW, ["AGAIN"]) == 1, "a gateway away settles nothing"
    assert "no gateway" in capsys.readouterr().err
    away.clear()
    assert backfill.main(tmp_path, NOW, ["AGAIN"]) == 1, "a day not given is named"
    said = capsys.readouterr()
    assert sorted(asked) == ["ISF", "SPY"], "each line asked once"
    assert f"SPY {RECENT}" in said.out
    assert f"ISF {RECENT}" in said.err and "162" in said.err
    assert bars.by_day(path, SPY)[RECENT] == Source.IBKR
    assert bars.by_day(path, SPY)[OLD] == Source.BACKFILL, "older than thirty days"
    assert bars.by_day(path, ISF)[RECENT] == Source.BACKFILL, "kept where not given"
    assert [b.day for b in bars.daily(path, ISF)] == [OLD, RECENT, BROKERS]
    assert any(
        row["symbol"] == "ISF" and row["day"] == str(RECENT) and "162" in " ".join(row["why"])
        for row in fallbacks.read(path)
    )
    asked.clear()
    assert backfill.main(tmp_path, NOW, ["AGAIN"]) == 0
    assert asked == [], "nothing already settled is asked again"
