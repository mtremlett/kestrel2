"""Nothing that leads to real money takes a pass read on prices that stop before the last year: the
full ticket, the A-GATE's count and promotion each need it opened once and passed there too."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from last_year import answered

from lab import (
    feasibility,
    history_bars,
    judge_board,
    judge_counted,
    judge_final,
    judge_results,
    judge_ticket,
    judge_trial,
    ladder,
    promotion,
)
from lab.judge_final import Final, Said, Verdict

AT, NAME = datetime(2026, 12, 22, tzinfo=UTC), "trend blend"
LUCK = Said(True, 4.5, 3.88)
#: what a last year may have said, and whether real money may follow
ANSWERS = (
    (None, False),
    ("refused by luck", False),
    ("paper trial (luck)", False),
    ("passed", True),
)


@pytest.fixture(params=ANSWERS, ids=[str(said) for said, _ in ANSWERS])
def home(request: pytest.FixtureRequest, tmp_path: Path) -> tuple[Path, bool]:
    """A strategy the counted ladder passed on the sealed prices, its last year as told."""
    code = judge_counted.mark()
    judge_counted.keep(tmp_path, code, {}, (), AT)
    judge_final.record(tmp_path, NAME, Final(Verdict.PASSED, (), 0.3), {"luck": LUCK}, AT, "", code)
    rungs: dict[str, list[object]] = {"luck": [True, 4.5, 3.88], "costs": [True, None, None]}
    judge_results.keep(tmp_path, NAME, "passed", rungs, AT.date(), code)
    said, real = request.param
    if said is not None:
        answered(tmp_path, NAME, said)
    return tmp_path, real


def test_the_full_ticket_needs_the_last_year_passed_and_one_share_does_not(
    home: tuple[Path, bool],
) -> None:
    """Unopened, or a paper trial there, it keeps the trial's one share; refused there, nothing."""
    data, real = home
    assert judge_trial.passed(data) == ((NAME,) if real else ())
    refused = (data / judge_trial.OPENED).exists() and "refused" in judge_trial.last_years(data)[
        NAME
    ]
    assert judge_trial.on_trial(data) == (() if real or refused else (NAME,))


def test_the_a_gates_count_needs_the_last_year_passed(
    home: tuple[Path, bool], capsys: pytest.CaptureFixture[str]
) -> None:
    data, real = home
    assert feasibility.main({"KESTREL2_DATA": str(data)}, []) == 0
    named = capsys.readouterr().out.partition(": ")[2].partition(" passed,")[0]
    assert named == (NAME if real else "none")


def test_promotion_needs_the_last_year_passed(home: tuple[Path, bool]) -> None:
    data, real = home
    plan = f"{{graduate: {NAME}; declared: 2026-12-20; fall: 100; losers: 5}}"
    if real:
        assert [c.strategy for c in promotion.graduates(plan, data)] == [NAME]
        return
    with pytest.raises(ValueError, match=NAME):
        promotion.graduates(plan, data)


def test_a_last_year_is_answered_once_for_its_own_window_and_only_after_it_was_opened(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No answer without an opening; the first stands; one of an older window is no longer seen."""
    with pytest.raises(judge_trial.NotEarned, match=NAME):
        judge_trial.answer_last_year(tmp_path, NAME, "passed", AT)
    answered(tmp_path, NAME, "refused by luck")
    with pytest.raises(judge_trial.VaultSeen, match=NAME):
        judge_trial.answer_last_year(tmp_path, NAME, "passed", AT)
    assert judge_trial.last_years(tmp_path) == {NAME: "refused by luck"}
    monkeypatch.setattr(ladder, "END", date(2027, 11, 12))
    assert judge_trial.last_years(tmp_path) == {}


@pytest.mark.parametrize(
    ("row", "said"),
    [
        (f"{NAME}: luck yes{judge_board.FINAL}passed; judged 2026-12-22", "passed"),
        (f"{NAME}: x{judge_board.FINAL}refused by luck; judged 2026-12-22", "refused by luck"),
        (f"{NAME}: hung, stopped after 600s and given no answer; judged 2026-12-22", "no answer"),
        (f"another: x{judge_board.FINAL}passed; judged 2026-12-22", "no answer"),
    ],
)
def test_the_board_keeps_what_its_own_row_said_of_the_opened_year(
    tmp_path: Path, row: str, said: str
) -> None:
    opening = judge_trial._opening(tmp_path, NAME)
    opening.parent.mkdir(parents=True)
    opening.write_text("{}\n", encoding="utf-8")
    judge_board.keep_last_year(tmp_path, NAME, (row, "holding US shares"), AT.date())
    assert judge_trial.last_years(tmp_path) == {NAME: said}
    (kept,) = opening.parent.glob("*.answer.json")
    assert json.loads(kept.read_text(encoding="utf-8"))["to"] == ladder.END.isoformat()


def test_a_row_on_sealed_prices_says_the_last_year_was_not_seen() -> None:
    assert judge_board.unseen((history_bars.SEALED_TO,)) == "; last year not seen"
    assert judge_board.unseen((history_bars.SEALED_TO, ladder.END)) == ""
    assert judge_ticket.TRIAL_SHARES == 1
