"""A bar span of the intraday soak that was due and not there is told him once, after the close."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import ClassVar

import pytest
from test_running import MON, _desk
from test_running_say_soak import READY

from desk import bar_rounds, running, soak_record, venues
from desk.intraday import Span


class _Five:
    span: ClassVar[Span] = Span.FIVE_MINUTES


class _One(_Five):
    span: ClassVar[Span] = Span.ONE_MINUTE


def _day(
    root: Path, monkeypatch: pytest.MonkeyPatch, gone: tuple[Span, ...], at: tuple[int, ...]
) -> list[str]:
    desk, post = _desk(root)

    def fed(_desk: object, _lines: object, span: Span, _now: object) -> dict[str, list[int]]:
        return {} if span in gone else {"VUAG": [1]}

    monkeypatch.setattr(bar_rounds, "_trading", lambda *_: True)
    monkeypatch.setattr(bar_rounds, "_rules", lambda _d: {"zoo_five": _Five, "zoo_one": _One})
    monkeypatch.setattr(bar_rounds, "_lines", lambda *_: {"VUAG": None})
    monkeypatch.setattr(bar_rounds, "_latest", fed)
    opened = venues.hours("LSE", MON.date()).open
    for minutes in at:
        soak_record.record(replace(desk, zoo=True), "LSE", opened + timedelta(minutes=minutes))
    for hour in (12, 21, 22):  #: at noon the markets have not shut
        running._say(desk, MON.replace(hour=hour, minute=0), READY)
        if hour == 12:
            assert not [c for c in post.call_args_list if "late or missing" in str(c.args[0])]
    return [str(c.args[0]) for c in post.call_args_list if "late or missing" in str(c.args[0])]


def test_the_evening_names_a_bar_span_that_came_late_or_was_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (words,) = _day(tmp_path / "late", monkeypatch, (Span.ONE_MINUTE,), (30, 35))
    assert "1m" in words and "London" in words and "5m" not in words, words
    assert "not evidence" in words
    assert not _day(tmp_path / "fed", monkeypatch, (), (30, 35))
    both = (Span.ONE_MINUTE, Span.FIVE_MINUTES)
    (early,) = _day(tmp_path / "early", monkeypatch, both, (3,))  #: no 5m bar is due yet
    assert "1m" in early and "5m" not in early, early
