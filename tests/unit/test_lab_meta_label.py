"""The second judge sizes a rule's trades by their chance, judged on unseen trades only."""

import random

import pytest

from lab.meta_label import Trade, fit, tell


def _mornings(seed: int, count: int) -> list[Trade]:
    """A rule that wins 85% on high-volume mornings and loses 70% on the rest."""
    rng = random.Random(seed)  # noqa: S311 - a repeatable test draw
    book = []
    for _ in range(count):
        volume = rng.random()
        wins = rng.random() < (0.85 if volume > 0.5 else 0.3)
        book.append(Trade(volume, 1.0 if wins else -1.0))
    return book


def test_a_rule_whose_wins_come_on_one_kind_of_morning_is_better_sized_out_of_sample() -> None:
    told = tell(_mornings(7, 400), in_sample=200)
    assert told.trades == 200
    assert told.sized_gain > told.flat_gain > 0


def test_the_judge_reads_only_its_in_sample_trades_and_refuses_a_book_it_cannot_split() -> None:
    book = _mornings(7, 400)
    changed = book[:200] + [Trade(t.feature, -t.gain) for t in book[200:]]
    assert tell(changed, 200).sized_gain == -tell(book, 200).sized_gain
    assert fit(book[:200]).size(0.9) > 1 > fit(book[:200]).size(0.1)
    with pytest.raises(ValueError, match="4 trades"):
        fit(book[:3])
    with pytest.raises(ValueError, match="one feature value"):
        fit([Trade(1.0, 1.0)] * 5)
