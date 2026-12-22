"""Nothing that leads to real money takes a pass read on prices that stop before the last year: the
full ticket, the A-GATE's count and promotion each need it opened once and passed there too."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from last_year import answered

from desk import venues
from lab import (
    feasibility,
    history_bars,
    judge_board,
    judge_counted,
    judge_final,
    judge_path,
    judge_rates,
    judge_results,
    judge_trial,
    ladder,
    promotion,
)
from lab.judge_final import Final, Said, Verdict
from lab.judge_kept import Store

AT, NAME = datetime(2026, 12, 22, tzinfo=UTC), "trend blend"
LUCK = Said(True, 4.5, 3.88)
NO_YEAR = "no answer, its last year was not in the prices"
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
        (f"{NAME}: x{judge_board.SEEN}{judge_board.FINAL}passed; judged 2026-12-22", "passed"),
        (f"{NAME}: x{judge_board.NOT_SEEN}{judge_board.FINAL}passed; judged 2026-12-22", NO_YEAR),
        (f"{NAME}: luck yes{judge_board.FINAL}passed; judged 2026-12-22", NO_YEAR),
        (
            f"{NAME}: x{judge_board.SEEN}{judge_board.FINAL}refused by luck; judged 2026-12-22",
            "refused by luck",
        ),
        (f"{NAME}: hung, stopped after 600s and given no answer; judged 2026-12-22", "no answer"),
        (f"another: x{judge_board.SEEN}{judge_board.FINAL}passed; judged 2026-12-22", "no answer"),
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


def test_a_year_is_seen_only_when_every_session_of_it_is_in_the_prices() -> None:
    """One bar past the seal is no year: all New York's sessions to the window's end are asked."""
    year = venues.sessions("US", history_bars.SEALED_TO + timedelta(1), ladder.END)
    assert len(year) > 245 and judge_board.unseen(year) == []
    assert judge_board.unseen((history_bars.SEALED_TO,)) == list(year)
    assert judge_board.unseen((history_bars.SEALED_TO, ladder.END)) == list(year[:-1])
    assert judge_board.unseen((*year[:100], *year[101:])) == [year[100]]


def _run_on_the_last_year(home: Path, store: Store, fall: float) -> tuple[str, str]:
    """The planted strategy judged on the sealed prices, then on its year opened: both rows."""
    judge_path.plant(home, fall)
    judge_counted.keep(home, judge_counted.mark(), judge_rates.MEASURED, (), AT)
    who, on = judge_path.STRATEGY, judge_path.JUDGED
    sealed = history_bars.reader(home, sealed=True)
    before = judge_board.command(sealed, on, only=who, store=store, keep=home)
    assert judge_trial.passed(home) == ()
    door = judge_board._door(home, who, opened=True)
    after = judge_board.command(door, on, only=who, store=store, keep=home)
    judge_board.keep_last_year(home, who, after, on)
    return before[0], after[0]


def test_a_strategy_that_falls_in_its_last_year_never_reaches_real_money_though_it_passed_before_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The board's own path on planted prices, one kept store for all of it (the rungs' own proofs
    are not this test's). Both markets are one to the seal, and there the strategy passes; one then
    loses 70% in a night of the last year. Opened, the first passes again; the second is refused:
    the opened run read that year, and no answer kept from the sealed one stood in for it."""
    monkeypatch.setattr(judge_board, "_proved", lambda _: judge_board.BOARD_RUNGS)
    store, who = Store(tmp_path / "judge_kept"), judge_path.STRATEGY
    end = f"{judge_board.FINAL}{judge_board.PASSED}; judged {judge_path.JUDGED}"
    good = _run_on_the_last_year(tmp_path / "a", store, 0.0)
    bad = _run_on_the_last_year(tmp_path / "b", store, 0.7)
    assert good[0] == bad[0] and good[0].endswith(judge_board.NOT_SEEN + end)
    assert good[1].endswith(judge_board.SEEN + end)
    assert judge_board.SEEN in bad[1] and not bad[1].endswith(end)
    assert judge_trial.passed(tmp_path / "a") == (who,) and judge_trial.passed(tmp_path / "b") == ()
    assert judge_trial.last_years(tmp_path / "b")[who].startswith("refused by")


def test_a_store_that_lacks_a_day_of_the_last_year_is_refused_and_spends_no_look(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A stale store: the strategy is told the day, nothing is written, and its look is kept."""
    monkeypatch.setattr(judge_path, "SPAN", judge_path.SPAN - 7)
    judge_path.plant(tmp_path)
    code, who = judge_counted.mark(), judge_path.STRATEGY
    judge_counted.keep(tmp_path, code, {}, (), AT)
    judge_final.record(tmp_path, who, Final(Verdict.PASSED, (), 0.3), {"luck": LUCK}, AT, "", code)
    judge_results.keep(tmp_path, who, "passed", {"luck": [True, 4.5, 3.88]}, AT.date(), code)
    with pytest.raises(judge_board.Refused, match="stays sealed: .* has no bar on 2026-11-09"):
        judge_board._door(tmp_path, who, opened=True)
    assert not (tmp_path / judge_trial.OPENED).exists()
