"""share_exits takes its breakout days from share_triggers, never from a test of its own."""

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.store import Bar
from lab import share_exits, share_triggers

D = Decimal
ROWS = [
    ("99", "100", "98", "99"),
    ("100", "101", "99", "100"),
    ("101", "102", "100", "101"),
    ("102", "104", "100", "103"),
    ("103", "106", "102", "103.5"),
    ("101", "101.5", "99", "100"),
]


def test_lab_share_exits_buys_on_the_days_the_breakouts_of_share_triggers_name(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    bars = [
        Bar(date(2024, 3, 4) + timedelta(k), D(o), D(h), D(lo), D(c), 1000)
        for k, (o, h, lo, c) in enumerate(ROWS)
    ]
    asked: list[int] = []

    def none_fire(_high: Sequence[float], _close: Sequence[float], back: int) -> list[int]:
        asked.append(back)
        return []

    monkeypatch.setattr(share_triggers, "breakouts", none_fire)
    monkeypatch.setattr(share_exits, "breakouts", none_fire, raising=False)
    for words in (["ZZZ", "3", "0.08"], ["ZZZ", "3", "0.08", "1000", "0.5", "5", "10"]):
        asked.clear()
        assert share_exits.main(words, lambda _: bars) == 0
        said = capsys.readouterr().out
        assert asked and set(asked) == {3}, f"share_triggers' breakouts never asked: {said}"
        assert "bought" not in said, said
