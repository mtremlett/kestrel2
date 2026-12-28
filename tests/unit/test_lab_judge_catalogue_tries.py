import numpy as np

from desk.grimes import GRIMES
from lab import (
    card_rows,
    judge_board,
    judge_book,
    judge_luck,
    judge_tries,
    rulebook,
    search_door,
    variants,
)
from lab.judge_rung_market import BATCH_MARK
from lab.judge_strategies import EIGHT


def test_a_catalogue_rules_luck_mark_counts_every_rule_and_setting_and_193_rules_of_no_edge_all_miss_it() -> (  # noqa: E501 - the card names this check
    None
):
    """Every rule of the research book, every setting its rows try, Grimes's ten and the board's
    own eight are each one try, with each rule on record elsewhere, once; the mark that count sets
    is over the four strategies' 3.16; and of 193 planted books of no edge none reaches it."""
    from lab import judge_catalogue_tries

    book = rulebook.specs()
    known = {*book, *rulebook.daily(), *(v.spec.name for v in variants.family(book)), *EIGHT}
    known |= set(GRIMES)  #: the ten the board also takes (RB-403)
    known |= set(search_door.names())  #: the frozen list's, run or not
    says = {card: row.says for card, row in card_rows.rows(card_rows.CARDS).items()}
    own = {c for c, s in says.items() if not isinstance(s.get("copies"), list)}  #: no exact copy
    settings = sum(len(set(s.get("tried", ()))) for s in says.values())
    tried = judge_tries.count(judge_catalogue_tries.tried())
    assert tried == len(known | own) + settings > 800
    again = judge_catalogue_tries.tried(("searched_rule[n=3]", "searched_rule[n=3]", EIGHT[0]))
    assert judge_tries.count(again) == tried + 1
    mark = judge_tries.mark(tried)
    assert mark > 3.8 > judge_tries.FLOOR_MARK
    rng = np.random.default_rng(351)
    for _ in range(193):
        days = rng.normal(0.0, 0.01, 2520)
        planted = judge_book.Book((), days, ())
        got = judge_luck.read(planted, 0.0, 100, mark)
        assert isinstance(got, judge_luck.Read) and got.figure < mark


def test_the_real_money_mark_is_shared_over_every_strategy_tried_and_rises_with_each_one() -> None:
    """RB-1057: the mark that binds is worked out from the whole list, settings too, not from the 33
    cards first filed: with 1,300 tries and more it asks over 3.9 where it asked 2.96, whichever
    strategy is asked about; one more on record raises it, and it is never under what stood."""
    from lab import judge_catalogue_tries

    ledger, mark = judge_catalogue_tries.ledger(), judge_catalogue_tries.real_money()
    assert ledger >= judge_tries.count(judge_catalogue_tries.tried()) + 4
    assert mark == judge_tries.shared(ledger) > 3.9 > BATCH_MARK
    more = [judge_tries.Try("grid find", (("n", n),)) for n in range(700)]
    assert judge_catalogue_tries.ledger(more) == ledger + 700
    assert judge_catalogue_tries.real_money(more) > mark
    assert judge_catalogue_tries.real_money(more[:1] * 9) == judge_tries.shared(ledger + 1)
    up = {r.name: dict(r.marks) for r in judge_board._marked(judge_board.BOARD_RUNGS, 3.16, mark)}
    assert up["market"] == {"left": mark} and up["luck"] == {"mark": 3.16}
    assert up["years"] == {"floor": 0.0, "worst": -2.0}
