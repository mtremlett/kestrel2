"""The night asks how far back prices go when no fresh answer is kept (RB-1035)."""

import json
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import venues
from desk.lines import Line
from desk.store import Bar
from lab import depth, depth_due, universe

DAY = date(2026, 11, 13)


def _bars(line: Line, day: date) -> tuple[Bar, ...]:
    days = venues.sessions(line.venue, day - timedelta(20), day - timedelta(1))
    prices = [Decimal(100 + n % 3) for n in range(len(days))]
    return tuple(Bar(d, p, p, p, p, 1000) for d, p in zip(days, prices, strict=True))


def _keep(home: Path, day: date, *firsts: str | None) -> None:
    answers = [{"source": "ibkr", "first": first} for first in firsts]
    record = {"asked": f"{day}T02:30:00+00:00", "answers": answers}
    (home / "depth.json").write_text(json.dumps(record), "utf-8")


def test_the_night_asks_how_far_back_prices_go_when_no_fresh_answer_is_kept(
    tmp_path: Path,
) -> None:
    asked: list[Path] = []

    def asks(home: Path) -> int:
        asked.append(home)
        _keep(home, DAY, "2000-01-03")
        return 0

    def night() -> str:
        return universe.nightly(tmp_path, DAY, universe.SP500[:1], _bars, depth=asks)

    assert "how far back" not in night()
    assert asked == [tmp_path]
    night()
    assert len(asked) == 1
    _keep(tmp_path, DAY - timedelta(30), "2000-01-03")
    night()
    assert len(asked) == 1
    _keep(tmp_path, DAY - timedelta(31), "2000-01-03")
    night()
    assert len(asked) == 2
    (tmp_path / "depth.json").write_text("half a rec", "utf-8")
    night()
    assert len(asked) == 3


def test_a_depth_question_that_cannot_be_asked_is_said_and_the_refresh_stands(
    tmp_path: Path,
) -> None:
    def night(ask: universe.Depth) -> str:
        said = universe.nightly(tmp_path, DAY, universe.SP500[:1], _bars, depth=ask)
        assert "1 lines refreshed" in said
        return said

    def unreached(_: Path) -> int:
        raise OSError("no route to the gateway")

    def silent(home: Path) -> int:
        _keep(home, DAY, None, None)
        return 0

    assert "not asked tonight: no route to the gateway" in night(unreached)
    assert "not asked tonight: a desk round runs" in night(lambda _: 1)
    assert "the broker told no first day" in night(silent)
    assert "the broker told no first day" in night(silent), "and it is asked again"


def test_the_nights_command_is_the_depth_commands_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    got: list[Path] = []

    def main(home: Path, now: datetime, clock: Callable[[], datetime]) -> int:
        assert now.tzinfo is UTC
        assert clock() >= now
        got.append(home)
        return 1

    monkeypatch.setattr(depth, "main", main)
    assert depth_due.command(tmp_path) == 1
    assert got == [tmp_path]
