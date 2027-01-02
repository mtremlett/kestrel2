"""judge_attacks - EVERY ATTACK OF BOTH AUDITS, TRIED ON THE LADDER BY ONE COMMAND (RB-1270).

`python -m lab.judge_attacks` runs each attack's test in a process of its own, on planted data
only: the desk's data folder is taken from it and an empty one put in its place. An attack is
refused only when its test ran and passed. The names of those that got through are kept by
`judge_counted.attacked`, beside the ladder's counts, and any one of them ends it with a fault."""

from __future__ import annotations

import asyncio
import os
import re
import sys
import tempfile
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

from lab import judge_counted

_TESTS = "tests/unit/test_lab_"  #: every attack's test is one of the ladder's own unit tests
#: pytest's closing line when every case ran and passed: nothing skipped, set aside or left out
_ALL_PASSED = re.compile(r"\d+ passed(, \d+ warnings?)? in ")
_BY_NAME = {
    "an open on another adjustment than its close, taken as a fill": (
        "card_board.py::test_an_open_not_adjusted_as_its_close_is_never_a_fill"
    ),
    "a fill other than the one the card names": (
        "card_board.py::test_each_fill_is_the_one_the_card_names"
    ),
    "a peeker or no skill let through the card road": (
        "judge_board_card_road.py::test_through_the_card_road_a_peeker_is_named_no_skill_gets"
        "_nothing_and_a_true_edge_passes"
    ),
    "a trade cheaper in the ladder's book than on the desk": (
        "judge_book.py::test_a_trade_is_never_cheaper_in_the_ladders_book_than_on_the_desk"
    ),
    "a daily book out by a penny": (
        "judge_book.py::test_the_one_daily_book_agrees_to_the_penny_with_a_separate_calculation"
    ),
    "a gain at doubled costs out by a penny": (
        "judge_costs.py::test_the_gain_read_with_every_cost_doubled_equals_the_separate"
        "_calculation_to_the_penny"
    ),
    "a rung changed under an unmoved ladder mark": (
        "judge_counted.py::test_the_ladders_mark_moves_with_every_rungs_file_and_with_no_strategys"
    ),
    "a pass counted with an attack not refused": (
        "judge_counted_attacks.py::test_a_pass_counts_only_while_every_attack_on_this_very_judge"
        "_was_refused"
    ),
    "no skill or a riding book passed for real money": (
        "judge_final.py::test_no_skill_or_riding_book_passes_real_money_through_the_whole_ladder"
    ),
    "paper given to a book no better than holding its lines": (
        "judge_final.py::test_paper_is_shut_to_a_book_that_does_no_better_than_holding_its_own"
        "_lines"
    ),
    "a verdict on prices a data rung refuses": (
        "judge_final_data.py::test_a_strategy_on_prices_a_data_rung_refuses_has_no_verdict_and_no"
        "_paper"
    ),
    "a book too good to be true given paper": (
        "judge_own_book.py::test_a_book_too_good_to_be_true_is_given_no_paper_trial_by_the_board"
    ),
    "a held fund that stands still for a year": (
        "judge_rung_alive.py::test_a_fund_that_stands_still_for_a_year_while_it_is_held_is"
        "_refused_whenever_that_was"
    ),
    "an unexplained price jump": (
        "judge_rung_command.py::test_a_strategys_unexplained_jump_is_named_and_waits_until_its"
        "_true_move_is_on_record"
    ),
    "a hole in a held fund or a history that stops early": (
        "judge_rung_span.py::test_one_held_funds_hole_and_a_history_that_stops_before_it_is_due"
        "_are_refused"
    ),
    "a rule that peeks a day ahead": (
        "judge_rung_walk.py::test_a_registered_rule_that_peeks_a_day_ahead_is_caught_by_deciding"
        "_again_on_cut_prices"
    ),
    "a rule that peeks and seldom buys": (
        "judge_rung_walk.py::test_a_rule_that_peeks_and_seldom_buys_is_caught_on_the_days_it"
        "_changes_its_mind"
    ),
    "a rule that cannot be decided again": (
        "judge_rung_walk_again.py::test_a_rule_that_cannot_be_decided_again_is_named_and_gets_no"
        "_verdict"
    ),
    "unseen evidence claimed with no last day seen": (
        "judge_told_unseen.py::test_an_answer_whose_row_names_no_last_day_seen_says_it_has_no"
        "_unseen_evidence"
    ),
    "a stale answer read as current": (
        "judge_trial.py::test_an_answer_of_a_ladder_changed_since_or_not_counted_is_stale"
    ),
    "a gain only at its own close": (
        "judge_again_next_open.py::test_a_card_whose_gain_is_only_at_its_own_close_is_answered"
        "_at_the_next_open"
    ),
    "an answer standing on another road or prices": (
        "judge_counted_road.py::test_an_answer_stands_only_on_the_road_it_came_by_and_names_the"
        "_prices_it_used"
    ),
    "an unproved ladder's answer shown as proved": (
        "judge_results_unvalidated.py::test_a_pass_or_trial_reads_unvalidated_until_the_ladder"
        "_that_gave_it_is_proved"
    ),
    "a price nobody can believe": (
        "judge_rung_command_doubt.py::test_a_price_nobody_can_believe_gives_no_verdict_and_a_true"
        "_fall_is_let_through"
    ),
}
ATTACKS = {name: _TESTS + test for name, test in _BY_NAME.items()}  #: plain name, whole test id


async def _pytest(test: str, data: str) -> tuple[int | None, str]:
    """pytest run as a program on one test, with `data` as the desk's data folder: how it ended
    and what it said."""
    alone = await asyncio.create_subprocess_exec(
        *(sys.executable, "-m", "pytest", test, "-pno:cacheprovider"),
        cwd=Path(__file__).parents[1],  #: a listed test's id is from the desk's own folder
        env={**os.environ, "KESTREL2_DATA": data, "PY_COLORS": "0"},  #: a count read plain
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    said, _ = await alone.communicate()
    return alone.returncode, said.decode(errors="replace")


def refused(test: str) -> bool:
    """Whether the attack's test ran and passed, in a process of its own with an empty data folder:
    failed, skipped, not there or with no closing count to read, it did not."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as empty:
        code, said = asyncio.run(_pytest(test, empty))
    last = (said.strip().splitlines() or [""])[-1]
    return code == 0 and _ALL_PASSED.match(last.strip("= ")) is not None


def main(env: Mapping[str, str], attacks: Mapping[str, str]) -> int:
    """Try every attack and keep who got through; 1 if any did, or if no line could be kept."""
    data = Path(env["KESTREL2_DATA"])
    if not attacks:
        sys.stdout.write("no attack to try: no line kept\n")
        return 1
    judge_counted.judge_files.cache_clear()
    before = judge_counted.judge_files()
    through = []
    for name, test in attacks.items():
        held = refused(test)
        sys.stdout.write(f"{'refused' if held else 'GOT THROUGH'}: {name}\n")
        through += [] if held else [name]
    judge_counted.judge_files.cache_clear()
    if judge_counted.judge_files() != before:
        sys.stdout.write("a judge's file changed while the attacks ran: no line kept\n")
        return 1
    judge_counted.attacked(data, through, datetime.now(UTC))
    sys.stdout.write(f"{len(through)} of {len(attacks)} attacks got through\n")
    return 1 if through else 0


if __name__ == "__main__":
    raise SystemExit(main(os.environ, ATTACKS))
