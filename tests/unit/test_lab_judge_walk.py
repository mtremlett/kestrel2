"""judge_walk: each window is chosen on the days before it alone; the windows are one book."""

from __future__ import annotations

import numpy as np
import pytest

from lab import judge_book, judge_walk
from lab.judge_walk import Window

DAYS, KINDS, CAPITAL = 300, 10, 1_000_000
SETTINGS = (1, 2, 3, 4, 5, 6, 7)
RATES = {2: 0.01, 4: 0.004, 5: 0.004, 6: 0.004}  #: a lone peak at 2, a good stretch at 4 to 6
WINDOWS = (Window("first", 200, 250), Window("last", 250, 300))
COSTS = judge_book.Costs()


def _closes() -> judge_walk.Grid:
    """A line a setting, rising at its rate each day (flat when it has none)."""
    days = np.arange(DAYS)
    out: judge_walk.Grid = np.stack(
        [np.round(10_000 * (1 + RATES.get(n + 1, 0.0)) ** days) for n in range(KINDS)], axis=1
    ).astype(np.int64)
    return out


def _strategy(closes: judge_walk.Grid, setting: int) -> judge_walk.Grid:
    """Setting n holds the whole of line n from the first day."""
    held = np.zeros(closes.shape, dtype=np.int64)
    held[:, setting - 1] = judge_book.TAKEN
    return held


def _walk(closes: judge_walk.Grid, settings: tuple[int, ...] = SETTINGS) -> judge_walk.Walk:
    return judge_walk.walk(closes, _strategy, settings, WINDOWS, CAPITAL, COSTS)


def test_each_window_is_chosen_on_the_days_before_it_alone_and_the_unseen_windows_join_into_one_book(  # noqa: E501 - the card names this test
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    closes = _closes()
    walked = _walk(closes)
    assert [s.setting for s in walked.steps] == [
        5,
        5,
    ]  # the middle of the stretch, not the peak at 2
    money = CAPITAL
    for step, w in zip(walked.steps, WINDOWS, strict=True):  # each window's own book, end to end
        own = judge_book.run(
            closes[w.start : w.end], _strategy(closes, step.setting)[w.start : w.end], money, COSTS
        )
        assert step.book.equity == own.equity
        money = own.equity[-1]
    assert walked.joined.equity == walked.steps[0].book.equity + walked.steps[1].book.equity
    assert (
        len(walked.steps[0].chosen_on.equity) == 200
        and len(walked.steps[1].chosen_on.equity) == 250
    )
    # a day changed after a window's start changes nothing chosen for it
    changed = closes.copy()
    changed[200:, 3:6] = 1_000
    assert [s.setting for s in _walk(changed).steps][0] == walked.steps[0].setting
    # chosen on the window it judges, on purpose, the same change is seen
    monkeypatch.setattr(judge_walk, "_known", lambda c, w: c[: w.end])
    assert _walk(changed).steps[0].setting != walked.steps[0].setting


def test_one_setting_chooses_nothing_and_says_so_and_a_bad_walk_is_refused() -> None:
    one = _walk(_closes(), (4,))
    assert [(s.setting, s.picked) for s in one.steps] == [(4, False), (4, False)]
    assert one.worst in {"first", "last"}
    for bad in ((1, 2), (3, 2, 1)):
        with pytest.raises(ValueError, match="settings are one"):
            _walk(_closes(), bad)
    with pytest.raises(ValueError, match="not after"):
        judge_walk.walk(_closes(), _strategy, SETTINGS, (Window("early", 0, 5),), CAPITAL, COSTS)
