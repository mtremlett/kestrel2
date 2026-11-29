"""The desk step's one order cap (R-RUNNER-576): a step's day round and its intraday round share
one round list, so together they ask the broker at most paper.MAX_ORDERS times."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from unittest.mock import Mock

import pytest
import test_placing as tp
from test_bar_rounds import _Flip
from test_reports import END
from test_running import _desk, _step

from desk import bar_rounds, book, paper, rounds, watch


def test_a_step_with_a_day_and_an_intraday_round_sends_at_most_the_cap(
    monkeypatch: pytest.MonkeyPatch, tmp_path: object
) -> None:
    desk = replace(_desk(tmp_path)[0], rules={"flip": _Flip})  # type: ignore[arg-type]
    now, seen = datetime(2026, 12, 1, 9, 5, tzinfo=UTC), []
    monkeypatch.setattr(watch, "look", lambda *_, **__: watch.Look(now, (), {}))

    lists: list[list[book.Sent]] = []

    def day_round(*args: object, step: list[book.Sent] | None = None) -> None:
        lists.append(step if step is not None else args[5])  # type: ignore[arg-type]  # again: by place
        lists[-1].extend(book.Sent(f"d-{n}", 1, None, None) for n in range(paper.MAX_ORDERS))

    def intraday(*args: object) -> None:
        seen.append(len(args[4]))  # type: ignore[arg-type]  # the list the rounds before filled

    monkeypatch.setattr(rounds, "_again", lambda *_: {"LSE": {"x"}})
    monkeypatch.setattr(rounds, "_round", Mock(side_effect=day_round))
    monkeypatch.setattr(bar_rounds, "_intraday", Mock(side_effect=intraday))
    _step(monkeypatch, desk, now, [END], tp.EMPTY)
    assert len(lists) == 2 and lists[0] is lists[1], "the day's and the again round share a list"
    assert seen == [2 * paper.MAX_ORDERS], "the intraday round was handed the same spent list"
