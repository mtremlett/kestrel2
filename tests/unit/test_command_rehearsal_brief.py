"""The rehearsal's tests live one whole day of five-minute steps, once; every other case is a
day of half-hour steps through the same code, which gives the whole day's own verdict."""

from __future__ import annotations

import ast
import inspect
import re
from datetime import timedelta
from pathlib import Path

import pytest
import test_command_rehearsal as rehearsal
import test_command_rehearsal_steps as half_hours
import test_placing as tp
from test_command import FRI, SUNDAY, _run, _world
from test_reports import END
from test_running import fast_store

from desk import command, day, keeper, running_notes


def test_a_day_of_half_hour_steps_gives_the_whole_days_verdict_and_every_many_day_test_lives_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _world(monkeypatch)
    fast_store(tmp_path / keeper.HOT, 51)
    answers.update({tp.FILLS: [END], tp.ACCOUNT: tp.EMPTY})
    monkeypatch.setattr(command, "EVERY", timedelta(minutes=30))

    assert _run(tmp_path, SUNDAY, "--rehearse") == 0
    said = capsys.readouterr().out
    assert said.startswith("REHEARSAL GO: Fri 13 Nov lived again in 34 steps at the paper Gateway")
    assert "(0 failed and the next carried on)" in said and "the day's record made" in said
    (scratch,) = (tmp_path / "desk" / "rehearsals").iterdir()
    assert [record.day for record in day.records(scratch)] == [FRI]
    assert [note.what for note in running_notes.notes(scratch)] == [
        f"weather {FRI}",
        "orders LSE",
        "orders US",
    ]


RUN = re.compile(r"(?<!def )\b(?:_run|rehearse)\(")  #: a rehearsal run, never its definition


def test_the_one_whole_day_run_stands_alone_and_every_other_case_lives_half_hour_steps() -> None:
    lived = {  # each rehearsal test that lives days through the desk's real step
        name: inspect.getsource(test)
        for name, test in (vars(rehearsal) | vars(half_hours)).items()
        if name.startswith("test_") and "fast_store(" in inspect.getsource(test)
    }
    whole = {}  # a test whose first run comes before any half-hour setting: a whole day
    for name, source in lived.items():
        runs = [found.start() for found in RUN.finditer(source)]
        every = source.find("EVERY")
        if runs and (every < 0 or runs[0] < every):
            whole[name] = len(runs)
    assert len(lived) >= 2, "the rehearsal's tests of lived days are no longer found"
    assert len(whole) == 1, f"one test lives the whole day of five-minute steps, not {whole}"
    ((name, count),) = whole.items()
    assert count == 1, f"{name} lives a whole day and then {count - 1} more runs in the same test"


HERE = Path(__file__).parent
OLD, STEPS = HERE / "test_command_rehearsal.py", HERE / "test_command_rehearsal_steps.py"
WHOLE = "test_the_rehearsal_lives_the_last_session_again_on_its_own_record_with_no_market_trading"
STAY = (
    WHOLE,
    "test_the_rehearsal_runs_beside_a_held_account_and_leaves_its_holdings_and_stops_as_found",
    "test_the_held_account_rehearsal_lives_one_day_and_its_ending_judges_the_rest",
)
APART = (
    "test_the_rehearsal_names_each_failed_step_fill_and_leftover_and_rehearses_the_zoo_switch",
    "test_a_stalled_account_read_ends_no_go_naming_the_read_and_the_step_tally",
    "test_the_rehearsal_may_begin_on_a_weekday_once_the_markets_are_shut_and_far_from_the_next_open",
)


def _names(file: Path) -> set[str]:
    tree = ast.parse(file.read_text(encoding="utf-8"))
    return {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}


def test_the_whole_day_stays_where_the_book_names_it_and_the_half_hour_cases_live_apart() -> None:
    assert STEPS.exists(), "the half-hour cases have no rehearsal file of their own"
    old, steps = _names(OLD), _names(STEPS)
    assert set(STAY) <= old, f"left the file the book names: {sorted(set(STAY) - old)}"
    assert not old & set(APART), f"still beside the whole day: {sorted(old & set(APART))}"
    assert set(APART) <= steps, f"not in their own file: {sorted(set(APART) - steps)}"
    assert WHOLE not in steps, "the whole-day test lives in the half-hour file too"
    assert "test_command_rehearsal_steps" in Path(__file__).read_text(
        encoding="utf-8"
    ), "the one-whole-day check does not read the half-hour cases' file"
