from datetime import date
from pathlib import Path

import pytest

from lab import judge_board as jb
from lab import judge_job, rulebook


def test_the_ladder_job_judges_every_catalogue_rule_after_the_real_book_and_names_one_it_cannot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Once the door opens, the real book is judged first, then every rule of the research
    catalogue once by its name, each answer kept in the same place; a rule the board refuses is
    one line naming it and why, the rest still judged; any other fault stays loud."""
    catalogue = sorted(rulebook.specs())
    lacking, broken = catalogue[1], [""]
    asked: list[str | None] = []

    def board(_door: object, judged: date, **given: object) -> tuple[str, ...]:
        only = given.get("only")
        assert only is None or isinstance(only, str)
        asked.append(only)
        assert judged == date(2026, 12, 21) and given["keep"] == tmp_path
        assert getattr(given["store"], "root", None) == tmp_path / "judge_kept"
        if only == lacking:
            raise jb.Refused(f"{only}: its bars are not held")
        if only == broken[0]:
            raise KeyError("a fault of the code")
        return (f"{only or 'dual momentum'}: span yes", "holding US shares: compounded 1.00%")

    monkeypatch.setattr(jb, "command", board)
    said = judge_job.run(tmp_path, date(2026, 12, 21), lambda: None)
    assert asked[0] is None and sorted(map(str, asked[1:])) == catalogue
    assert said[0] == "dual momentum: span yes"
    assert [row for row in said if lacking in row and "not held" in row], said
    assert all(any(row.startswith(f"{r}: ") for row in said) for r in catalogue if r != lacking)

    broken[0] = catalogue[2]
    with pytest.raises(KeyError):
        judge_job.run(tmp_path, date(2026, 12, 21), lambda: None)


def test_an_open_door_has_the_board_judge_the_real_book_and_a_shut_one_judges_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A shut door raises before the board is asked, and nothing is kept under the data folder."""
    asked: list[object] = []
    monkeypatch.setattr(jb, "command", asked.append)

    def shut() -> None:
        raise ValueError("door shut")

    with pytest.raises(ValueError, match="door shut"):
        judge_job.run(tmp_path, date(2026, 12, 21), shut)
    assert not asked and not (tmp_path / "judge_kept").exists()
