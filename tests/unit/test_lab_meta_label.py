"""The second judge sizes a rule's trades by their chance, judged on unseen trades only."""

import random

import pytest

from lab.meta_label import Trade, fit, tell


def test_a_rule_whose_wins_come_on_one_kind_of_morning_is_better_sized_out_of_sample() -> None:
    rng = random.Random(7)  # noqa: S311 - a repeatable test draw
    book = []
    for _ in range(400):
        volume = rng.random()
        wins = rng.random() < (0.85 if volume > 0.5 else 0.3)
        book.append(Trade(volume, 1.0 if wins else -1.0))
    told = tell(book, in_sample=200)
    assert told.trades == 200
    assert told.sized_gain > told.flat_gain > 0
    changed = book[:200] + [Trade(t.feature, -t.gain) for t in book[200:]]
    assert tell(changed, 200).sized_gain == -told.sized_gain
    with pytest.raises(ValueError, match="4 trades"):
        fit(book[:3])
    with pytest.raises(ValueError, match="one feature value"):
        fit([Trade(1.0, 1.0)] * 5)
