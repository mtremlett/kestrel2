import numpy as np
import pytest

from desk.grimes import GRIMES
from lab import (
    card_rows,
    judge_board,
    judge_book,
    judge_luck,
    judge_rung_market,
    judge_tries,
    rulebook,
    search_door,
    variants,
)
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


def test_real_money_asks_one_fixed_bar_and_just_under_it_fails_whatever_was_tried(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """His 28 Dec (O860): 3.0 errors beyond what it holds passes and a hair less fails, and the
    board asks that same figure of every strategy however high luck's told mark has risen. A gain
    under 1% a year fails still, however sure it is."""
    for errors, a_year, stands in ((2.999, 0.02, False), (3.0, 0.02, True), (9.0, 0.009, False)):
        monkeypatch.setattr(judge_rung_market, "left", lambda _, got=(errors, a_year): got)
        for told in (3.16, judge_tries.mark(1_400), judge_tries.mark(100_000)):
            rungs = judge_board._marked(judge_board.BOARD_RUNGS, told, judge_rung_market.REAL_MONEY)
            up = {r.name: dict(r.marks) for r in rungs}
            assert up["market"] == {"left": 3.0} and up["luck"] == {"mark": told}
            assert up["years"] == {"floor": 0.0, "worst": -2.0}
            got = judge_rung_market.holdings(None, up["market"])  # type: ignore[arg-type]
            assert got is stands, (errors, a_year, told)
