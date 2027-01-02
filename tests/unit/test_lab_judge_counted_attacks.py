"""A pass from a ladder whose attack tests have not all passed on it is no pass (RB-1270)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from lab import feasibility, judge_counted, judge_final, judge_path, judge_results, judge_trial
from lab.judge_final import Final, Said, Verdict

AT, NAME = datetime(2026, 12, 22, tzinfo=UTC), "trend blend"
LUCK = Said(True, 4.5, 3.88)
ATTACKS = Path("judge", "attacks.jsonl")  #: a row each time the attack tests were run


def _passed(data: Path) -> None:
    """The ladder as it is now, its rates counted, passes the strategy, its last year with it."""
    code = judge_counted.mark()
    judge_counted.keep(data, code, {}, (), AT)
    judge_final.record(data, NAME, Final(Verdict.PASSED, (), 0.3), {"luck": LUCK}, AT, "", code)
    rungs: dict[str, list[object]] = {"luck": [True, 4.5, 3.88], "costs": [True, None, None]}
    judge_results.keep(data, NAME, "passed", rungs, AT.date(), code)
    opening = judge_trial._opening(data, NAME)
    opening.parent.mkdir(parents=True)
    opening.write_text("{}\n", encoding="utf-8")
    judge_trial.answer_last_year(data, NAME, "passed", AT)


def _attacked(data: Path, ladder: str, judge: str, failed: tuple[str, ...] = ()) -> None:
    """One run of the attack tests kept: the ladder, the judge's own files and what got through."""
    row = {"ladder": ladder, "judge": judge, "failed": list(failed), "ran": AT.isoformat()}
    with (data / ATTACKS).open("a", encoding="utf-8") as out:
        out.write(json.dumps(row) + "\n")


def _gate(data: Path, capsys: pytest.CaptureFixture[str]) -> str:
    """Who the A-GATE's own command says has passed."""
    capsys.readouterr()
    assert feasibility.main({"KESTREL2_DATA": str(data)}, []) == 0
    return capsys.readouterr().out.partition(": ")[2].partition(" passed,")[0]


def test_a_pass_counts_only_while_every_attack_on_this_very_judge_was_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """No run of the attacks kept: the gate counts no pass and the ladder's words say UNVALIDATED,
    while a paper trial keeps its one share. A whole run on this judge opens the gate; a later one
    with an attack let through, one of another ladder, or any change to a judge's file shuts it."""
    with judge_path.facts_planted():
        _passed(tmp_path)
        assert _gate(tmp_path, capsys) == "none", "a ladder nobody has attacked gave a pass"
        assert "UNVALIDATED" in judge_counted.standing(tmp_path).words()
        assert judge_trial.on_trial(tmp_path) == (NAME,), "one share on paper needs no attack run"
        ladder, files = judge_counted.mark(), judge_counted.judge_files()
        _attacked(tmp_path, ladder, files)
        assert _gate(tmp_path, capsys) == NAME
        assert "UNVALIDATED" not in judge_counted.standing(tmp_path).words()
        _attacked(tmp_path, ladder, files, ("a planted look-ahead rule",))
        assert _gate(tmp_path, capsys) == "none"
        assert "a planted look-ahead rule" in judge_counted.standing(tmp_path).words()
        _attacked(tmp_path, "another ladder", files)
        assert _gate(tmp_path, capsys) == "none"
        _attacked(tmp_path, ladder, files)
        assert _gate(tmp_path, capsys) == NAME
        monkeypatch.setattr(judge_counted, "judge_files", lambda: "one judge's file changed")
        assert _gate(tmp_path, capsys) == "none", "the board's own file changed since the attacks"


def test_a_paper_trial_keeps_its_one_share_with_no_attack_run(tmp_path: Path) -> None:
    """The one share on paper asks the counted rates only: no attack run is needed for it."""
    code = judge_counted.mark()
    judge_counted.keep(tmp_path, code, {}, (), AT)
    got = Final(Verdict.PAPER_TRIAL, (), 0.3)
    judge_final.record(tmp_path, NAME, got, {"luck": LUCK}, AT, "", code)
    rungs: dict[str, list[object]] = {"luck": [True, 4.5, 3.88], "costs": [True, None, None]}
    judge_results.keep(tmp_path, NAME, Verdict.PAPER_TRIAL.value, rungs, AT.date(), code)
    assert not judge_counted.standing(tmp_path).validated
    assert judge_trial.on_trial(tmp_path) == (NAME,)
