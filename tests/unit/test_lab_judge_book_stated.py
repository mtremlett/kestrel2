"""The one book sets stated shares on a decision day and only then."""

import numpy as np

from lab import judge_book


def test_a_stated_share_is_set_on_a_decision_day_and_left_alone_on_every_other() -> None:
    closes = np.array([[100, 100], [103, 100], [200, 100]], dtype=np.int64)
    weights = np.full((3, 2), 5_000, dtype=np.int64)
    how = judge_book.How(decides=np.array([True, True, False]))
    free = judge_book.Costs(0, 0, 0)
    book = judge_book.run(closes, weights, 1_000_000, free, how=how)
    assert book.held == ((5_000, 5_000), (4_927, 5_075), (4_927, 5_075))
    gone = judge_book.run(closes * [[1], [1], [0]], weights, 1_000_000, free, how=how)
    assert gone.held[2] == (0, 0)  # a dead line is sold, decision or not
    part = how.days(slice(1, 3)).decides
    assert part is not None and part.tolist() == [True, False]
