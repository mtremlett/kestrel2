"""A strategy past its time is stopped and named, and the others are answered."""

import threading
from datetime import date

import pytest

from lab import judge, judge_board
from lab.judge_strategies import THE_FOUR


def test_a_strategy_past_its_time_is_stopped_and_named_and_the_rest_are_answered() -> None:
    """PF61: one strategy that hung cost the whole pass; now only its own column is lost."""
    never = threading.Event()
    up = judge.WRITTEN  # the hang is the question, never the rungs' planted proofs
    names = list(THE_FOUR)
    hung = names[0]

    def ask(name: str, _rung: judge.Rung) -> bool:
        if name == hung:
            never.wait(30)  # a strategy that never ends, freed at the end of the test
        return True

    got = judge_board.extend({}, up, ask, date(2026, 12, 15), limit=0.2)
    never.set()
    assert hung not in got
    assert sorted(got) == sorted(names[1:])
    assert all(c.answer for cells in got.values() for c in cells.values())

    def broken(_name: str, _rung: judge.Rung) -> bool:
        raise ZeroDivisionError("a fault, not a hang")

    with pytest.raises(ZeroDivisionError):
        judge_board.extend({}, up, broken, date(2026, 12, 15), limit=5)
