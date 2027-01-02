"""RB-1276: the nightly hand-off writes the page of strategies, whatever became of the tickets."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from desk.command import ROOT
from desk.lines import Line
from desk.store import Bar
from lab import judge_handoff, strategy_page

NIGHT = datetime(2027, 1, 2, 5, 0, tzinfo=UTC)


def _door(_line: Line) -> list[Bar]:
    """No price is asked for here: the hand-off's own work is stood in for."""
    raise AssertionError(f"{_line.symbol} was asked for")


def test_the_page_is_written_each_night_even_when_no_ticket_is_handed_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A night that hands over, one that refuses, and one whose page cannot be made."""

    def handed(*_: Any, **__: Any) -> list[str]:
        return []

    def refused(*_: Any, **__: Any) -> list[str]:
        raise ValueError("no close is held for the night")

    def unmade(*_: Any, **__: Any) -> int:
        raise ValueError("a kept stop cannot be read")

    page = tmp_path / strategy_page.PAGE
    (tmp_path / ROOT).mkdir(parents=True)
    for night, ends in ((handed, 0), (refused, 1)):
        page.unlink(missing_ok=True)
        monkeypatch.setattr(judge_handoff, "hand", night)
        assert judge_handoff.main(tmp_path, _door, NIGHT) == ends
        assert page.exists(), f"the night that ended {ends} wrote no page"

    before = page.read_bytes()
    made = before.decode("utf-8").split("page made ")[1][:10]
    capsys.readouterr()
    monkeypatch.setattr(strategy_page, "main", unmade)
    for night, ends in ((handed, 0), (refused, 1)):
        monkeypatch.setattr(judge_handoff, "hand", night)
        assert judge_handoff.main(tmp_path, _door, NIGHT) == ends
        told = capsys.readouterr().out
        assert "a kept stop cannot be read" in told and made in told
    assert page.read_bytes() == before

    page.unlink()
    assert judge_handoff.main(tmp_path, _door, NIGHT) == 1
    assert "there is none" in capsys.readouterr().out
