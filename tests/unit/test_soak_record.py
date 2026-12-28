"""The intraday soak's record: each strategy that ran in a day, with its bar span, once."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import ClassVar
from unittest.mock import Mock

import pytest
from test_running import MON, _desk

from desk import bar_rounds, goflat, intraday, placing, rounds, running, venues, watch
from desk.intraday import Span


class _Five:
    span: ClassVar[Span] = Span.FIVE_MINUTES


class _One(_Five):
    span: ClassVar[Span] = Span.ONE_MINUTE


class _Unfed(_Five):
    span: ClassVar[Span] = Span.FIFTEEN_MINUTES


def test_each_strategy_that_ran_is_written_once_a_day_with_its_span(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    hours = venues.hours("LSE", MON.date())
    monkeypatch.setattr(bar_rounds, "QUOTED", {"VUAG": Decimal("0.0005")})
    rules = {"zoo_five": _Five, "zoo_one": _One, "zoo_unfed": _Unfed}
    monkeypatch.setattr(intraday, "ZOO_RULES", rules)
    monkeypatch.setattr(intraday, "today", Mock(return_value=[]))
    desk = replace(_desk(tmp_path)[0], zoo=True, rules={})

    def fed(_desk: object, _lines: object, span: Span, _now: object) -> dict[str, list[object]]:
        return {} if span is Span.FIFTEEN_MINUTES else {"VUAG": [Mock()]}

    monkeypatch.setattr(bar_rounds, "_latest", fed)
    monkeypatch.setattr(bar_rounds, "stops_first", Mock())
    live: list[str] = []
    monkeypatch.setattr(rounds, "_pending", lambda *a: live if a[3:] else [])
    monkeypatch.setattr(rounds, "_again", lambda *_: {})
    monkeypatch.setattr(goflat, "step", lambda *_, **__: [])
    monkeypatch.setattr(placing, "Paper", Mock())
    for name, answer in (("_owed", []), ("_listed", {}), ("_clean", True), ("_paper", Mock())):
        monkeypatch.setattr(running, name, Mock(return_value=answer))
    for name in ("_collect", "_stand"):
        monkeypatch.setattr(running, name, Mock())

    def work(now: object) -> None:
        running._work(desk, now, watch.Look(now, (), {}))  # type: ignore[arg-type]

    path = tmp_path / "intraday_soak.csv"
    work(hours.open - timedelta(minutes=30))
    assert not path.exists()
    live.append("LSE")
    for minutes in (20, 25):
        work(hours.open + timedelta(minutes=minutes))
    day = MON.date().isoformat()
    assert path.read_text(encoding="utf-8").splitlines() == [
        "day,strategy,span",
        f"{day},zoo_five,5m",
        f"{day},zoo_one,1m",
    ]
