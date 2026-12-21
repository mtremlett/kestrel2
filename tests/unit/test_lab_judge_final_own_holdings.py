import numpy as np
from numpy.typing import NDArray

from lab import judge_book, judge_final
from lab.judge_planted import HELD, PERIOD, PLANTED_CAPITAL, PlantedMarket, planted_market


def test_a_strategy_is_walked_and_counted_on_its_own_holdings_never_the_planted_rules() -> None:
    """On one planted market the planted rule walks well; a strategy holding only its losing days
    walks at a loss, and one that bought once in 25 years is refused by luck as a single trade."""
    planted = planted_market(3, 1.0)
    days = np.arange(len(planted.closes))

    def holding(on: NDArray[np.bool_]) -> PlantedMarket:
        weights = np.where(on, judge_book.TAKEN, 0).astype(np.int64)[:, None]
        book = judge_book.run(planted.closes, weights, PLANTED_CAPITAL, judge_book.Costs())
        return PlantedMarket(planted.closes, weights, book)

    good = judge_final.walk_of(planted)
    assert good.figure is not None and good.figure > 2.0
    wrong = judge_final.walk_of(holding(days % PERIOD >= HELD))
    assert (
        wrong.figure is None or wrong.figure < 0.0
    ), f"held only on the losing days, yet walked at {wrong.figure:.2f}, the planted rule's figure"
    once = judge_final.answer(holding(days >= 1), [], 0)
    assert once.refused == ("luck",), f"one trade in 25 years refused by {once.refused}"
