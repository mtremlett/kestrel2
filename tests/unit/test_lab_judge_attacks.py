"""One command tries every attack of both audits on the ladder (RB-1270)."""

from __future__ import annotations

import json
from functools import cache
from importlib.util import find_spec
from pathlib import Path

import pytest

from lab import judge_counted

ROOT = Path(__file__).resolve().parents[2]
KEPT = Path("judge", "attacks.jsonl")  #: each run of the attacks, beside the ladder's counts
#: made-up attacks: the refused one also proves that the data folder it is given is an empty one
MADE_UP = """import os

import pytest


def test_refused() -> None:
    assert os.listdir(os.environ["KESTREL2_DATA"]) == []


def test_let_through() -> None:
    raise AssertionError("the planted breach was not refused")


@pytest.mark.parametrize("market", [])  #: no case left to try: pytest runs none and ends 0
def test_skipped(market: str) -> None:
    raise AssertionError(market)
"""
ON_MAIN = (  #: what the audits found on main, and what the row's landed cards brought
    "card_board.py::test_an_open_not_adjusted_as_its_close_is_never_a_fill",
    "card_board.py::test_each_fill_is_the_one_the_card_names",
    "judge_board_card_road.py::test_through_the_card_road_a_peeker_is_named_no_skill_gets_nothing"
    "_and_a_true_edge_passes",
    "judge_book.py::test_a_trade_is_never_cheaper_in_the_ladders_book_than_on_the_desk",
    "judge_book.py::test_the_one_daily_book_agrees_to_the_penny_with_a_separate_calculation",
    "judge_costs.py::test_the_gain_read_with_every_cost_doubled_equals_the_separate_calculation"
    "_to_the_penny",
    "judge_counted.py::test_the_ladders_mark_moves_with_every_rungs_file_and_with_no_strategys",
    "judge_counted_attacks.py::test_a_pass_counts_only_while_every_attack_on_this_very_judge"
    "_was_refused",
    "judge_final.py::test_no_skill_or_riding_book_passes_real_money_through_the_whole_ladder",
    "judge_final.py::test_paper_is_shut_to_a_book_that_does_no_better_than_holding_its_own_lines",
    "judge_final_data.py::test_a_strategy_on_prices_a_data_rung_refuses_has_no_verdict_and_no"
    "_paper",
    "judge_own_book.py::test_a_book_too_good_to_be_true_is_given_no_paper_trial_by_the_board",
    "judge_rung_alive.py::test_a_fund_that_stands_still_for_a_year_while_it_is_held_is_refused"
    "_whenever_that_was",
    "judge_rung_command.py::test_a_strategys_unexplained_jump_is_named_and_waits_until_its_true"
    "_move_is_on_record",
    "judge_rung_span.py::test_one_held_funds_hole_and_a_history_that_stops_before_it_is_due_are"
    "_refused",
    "judge_rung_walk.py::test_a_registered_rule_that_peeks_a_day_ahead_is_caught_by_deciding_again"
    "_on_cut_prices",
    "judge_rung_walk.py::test_a_rule_that_peeks_and_seldom_buys_is_caught_on_the_days_it_changes"
    "_its_mind",
    "judge_rung_walk_again.py::test_a_rule_that_cannot_be_decided_again_is_named_and_gets_no"
    "_verdict",
    "judge_told_unseen.py::test_an_answer_whose_row_names_no_last_day_seen_says_it_has_no_unseen"
    "_evidence",
    "judge_trial.py::test_an_answer_of_a_ladder_changed_since_or_not_counted_is_stale",
    "judge_results_unvalidated.py::test_a_pass_or_trial_reads_unvalidated_until_the_ladder_that"
    "_gave_it_is_proved",
)
TO_COME = (  #: the checks of the row's cards still open when this was written
    "judge_again_next_open.py::test_a_card_whose_gain_is_only_at_its_own_close_is_answered_at_the"
    "_next_open",
    "judge_counted_road.py::test_an_answer_stands_only_on_the_road_it_came_by_and_names_the_prices"
    "_it_used",
    "judge_rung_command_doubt.py::test_a_price_nobody_can_believe_gives_no_verdict_and_a_true_fall"
    "_is_let_through",
)


def _runs(data: Path) -> list[dict[str, object]]:
    """Every run of the attacks kept under `data`, oldest first."""
    path = data / KEPT
    return [json.loads(x) for x in path.read_text("utf-8").splitlines()] if path.exists() else []


def test_one_command_tries_every_attack_and_one_that_got_through_stops_the_ladder_being_read(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An attack is refused only when its test ran and passed. One let through, skipped or nowhere
    is named in the kept line, in what is said and in the ladder's own words, and the command ends
    with a fault; all refused, the words say UNVALIDATED no more; no attack at all keeps no line."""
    assert find_spec("lab.judge_attacks"), "no command tries the attacks on the ladder"
    from lab import judge_attacks

    data, made = tmp_path / "data", tmp_path / "test_made_up_attacks.py"
    data.mkdir()
    (data / "a_real_price.txt").write_text("no attack may read this", encoding="utf-8")
    made.write_text(MADE_UP, encoding="utf-8")
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")  #: its own root
    home = {"KESTREL2_DATA": str(data)}
    held = {"a breach refused": f"{made}::test_refused"}
    through = {
        "a breach let through": f"{made}::test_let_through",
        "a breach nobody asked": f"{made}::test_skipped",
        "a breach with no test": f"{made}::test_nowhere",
    }

    assert judge_attacks.main(home, {}) != 0, "a run of no attack proved a ladder"
    assert _runs(data) == []
    assert judge_attacks.main(home, held | through) != 0
    (kept,) = _runs(data)
    assert kept["failed"] == sorted(through)
    assert (kept["ladder"], kept["judge"]) == (judge_counted.mark(), judge_counted.judge_files())
    said, words = capsys.readouterr().out, judge_counted.standing(data).words()
    assert "UNVALIDATED" in words
    assert all(name in said and name in words for name in through)
    assert "a breach refused" not in words
    assert judge_attacks.main(home, held) == 0
    assert _runs(data)[1]["failed"] == []
    assert "UNVALIDATED" not in judge_counted.standing(data).words()

    #: as the list names one: from the desk's folder, under the desk's own quiet settings
    ours = "tests/unit/test_lab_judge_counted_attacks.py::test_a_paper_trial_keeps_its_one_share"
    assert judge_attacks.refused(ours + "_with_no_attack_run"), "the command reads no pass"
    listed = set(judge_attacks.ATTACKS.values())
    there, to_come = ({f"tests/unit/test_lab_{x}" for x in part} for part in (ON_MAIN, TO_COME))
    assert there | to_come <= listed, "an audit's breach is on no list"
    for file, _, name in (attack.partition("::") for attack in sorted(listed - to_come)):
        assert f"\ndef {name}(" in (ROOT / file).read_text("utf-8"), f"{file} holds no {name}"


def test_a_run_under_which_a_judges_file_changed_keeps_no_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The mark of the judge's files is kept by a process, so it is cleared and asked again."""
    from lab import judge_attacks

    marks = iter(("as it began", "as it ended"))
    monkeypatch.setattr(judge_counted, "judge_files", cache(lambda: next(marks)))
    home = {"KESTREL2_DATA": str(tmp_path)}
    assert judge_attacks.main(home, {"a breach": f"{tmp_path}/test_none.py::test_none"}) != 0
    assert _runs(tmp_path) == []
