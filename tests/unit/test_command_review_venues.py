"""The review asks for tomorrow's prices: a market still open is no trouble."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime, tzinfo
from pathlib import Path
from unittest.mock import Mock

import pytest

from desk import command, keeper, running_notes
from desk.lines import TRADED, Line
from desk.store import Bar

FRI, MON, TUE = date(2027, 1, 8), date(2027, 1, 11), date(2027, 1, 12)


def test_a_market_not_yet_shut_is_set_aside_with_no_trouble_note_and_an_overdue_one_is_still_noted(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    london = {line for line in TRADED if line.venue == "LSE"}
    us = {line.symbol for line in TRADED if line.venue == "US"}
    evening = datetime(2027, 1, 11, 18, 0, tzinfo=UTC)
    morning = datetime(2027, 1, 12, 8, 0, tzinfo=UTC)

    def noted(case: str, now: datetime, missing: tuple[date, ...]) -> list[str]:
        class Clock(datetime):
            @classmethod
            def now(cls, tz: tzinfo | None = None) -> Clock:
                return cls.fromtimestamp(now.timestamp(), tz)

        def saved(
            _home: Path, _day: date, lines: Sequence[Line]
        ) -> tuple[dict[Line, tuple[Bar, ...]], frozenset[str]]:
            if any(line.venue == "US" for line in lines):
                raise keeper.Stale("no US bars are held", missing)
            return {line: () for line in lines}, frozenset()

        monkeypatch.setattr(command, "datetime", Clock)
        monkeypatch.setattr(keeper, "saved", saved)
        root = tmp_path / case
        held, parked = command._desk(root, Mock(), tmp_path).held(TUE)
        assert set(held) == london and set(parked) == us
        return [note.what for note in running_notes.notes(root)]

    assert noted("still open", evening, (MON,)) == []
    assert noted("overdue", morning, (MON,)) == ["trouble US not readied"]
    assert noted("older day", evening, (FRI, MON)) == ["trouble US not readied"]
    assert noted("never readied", evening, ()) == ["trouble US not readied"]
