"""RB-1110: a strategy in standing has a day it is judged again, for its answer's age alone."""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from test_lab_judge_trial import BLEND, RUNGS, _count

from lab import judge_board, judge_counted, judge_handoff, judge_results
from lab.judge_final import Verdict

LOSES, YOUNG = "dual momentum", "ten-month average"
OLD = date(2026, 12, 21)


def _kept(home: Path, name: str, verdict: Verdict, judged: date) -> bool:
    """One answer of today's ladder, given on this day, by the board's one writer."""
    rungs: dict[str, list[object]] = {rung: [True, 4.5, 3.9] for rung in RUNGS}
    return judge_results.keep(home, name, verdict.value, rungs, judged, judge_counted.mark())


def test_an_answer_over_three_months_old_is_asked_again_and_told_kept_or_lost(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two answers of 21 December and one of 10 January, on 20, 23 and 24 March."""
    _count(tmp_path)
    for name, judged in ((BLEND, OLD), (LOSES, OLD), (YOUNG, date(2027, 1, 10))):
        _kept(tmp_path, name, Verdict.PAPER_TRIAL, judged)
    asked: list[str] = []
    late = datetime(2027, 3, 23, 2, tzinfo=UTC)

    def ask(
        _: object, day: date, *__: object, only: str | None = None, **___: object
    ) -> tuple[str, ...]:
        """The board's door: the blend says the very same again, the other is refused."""
        asked.append(str(only))
        verdict = Verdict.REFUSED if only == LOSES else Verdict.PAPER_TRIAL
        _kept(tmp_path, str(only), verdict, day)
        return (f"{only}: answered",)

    monkeypatch.setattr(judge_board, "command", ask)
    assert judge_handoff.ask_again(tmp_path, datetime(2027, 3, 20, 2, tzinfo=UTC)) == []
    assert not asked, "none is over three months old yet"
    told = judge_handoff.ask_again(tmp_path, late)
    assert sorted(asked) == sorted((BLEND, LOSES)), "the two old answers alone are asked again"
    for name, word, other in ((BLEND, "kept", "lost"), (LOSES, "lost", "kept")):
        (line,) = [one for one in told if one.startswith(f"{name}: ")]
        assert word in line and other not in line and OLD.isoformat() in line
    assert judge_results.newest(tmp_path)[BLEND]["judged"] == "2027-03-23", "its new day is kept"
    asked.clear()
    assert judge_handoff.ask_again(tmp_path, datetime(2027, 3, 24, 2, tzinfo=UTC)) == []
    assert not asked, "an answer given again is young again"
    assert not _kept(tmp_path, BLEND, Verdict.PAPER_TRIAL, date(2027, 6, 23)), "three months to"

    def refuse(*_: object) -> None:
        raise ValueError("prices late")

    monkeypatch.setattr(judge_handoff, "made", refuse)
    assert judge_handoff.main(tmp_path, lambda _: [], datetime(2027, 6, 24, 2, tzinfo=UTC)) == 1
    assert "standing kept" in capsys.readouterr().out, "news is told though no ticket is handed"
