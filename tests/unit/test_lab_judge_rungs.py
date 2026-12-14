"""The judge finds its rungs by what each rung's own file says of itself (`lab/judge_rung.py`)."""

from __future__ import annotations

from pathlib import Path

import pytest

from lab import judge, judge_kept, judge_rung

RUNG_FILE = """
from lab.judge_rung import Answer, Rung, Said
def says():
    rung = Rung("{name}", (("k", 1.0),), lambda world, marks: True)
    return Said({place}, rung, (rung.marks, {{"none": Answer(True, 1.0, 3)}}), {{}})
"""


def _plant(folder: Path, name: str, place: int) -> None:
    (folder / f"judge_rung_{name}.py").write_text(RUNG_FILE.format(name=name, place=place))


def test_a_rung_in_a_new_file_is_asked_in_its_place_with_no_older_file_changed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.syspath_prepend(str(tmp_path))
    shipped = judge_rung.find()
    assert [f.said.rung.name for f in shipped] == ["costs", "luck"]
    assert tuple(f.said.rung for f in shipped) == judge.WRITTEN
    assert dict(shipped[0].said.rung.marks) == {"floor": 0.0} and dict(
        shipped[1].said.rung.marks
    ) == {"mark": 3.16}
    assert judge.OWNER["costs-1.5"] == "costs" and judge.OWNER["luck-none"] == "luck"
    _plant(tmp_path, "zeta", 0)
    _plant(tmp_path, "omega", 9)
    both = judge_rung.find(tmp_path, "")
    assert [f.said.rung.name for f in both] == ["zeta", "omega"]
    assert shipped == judge_rung.find(), "no older file changed"


def test_two_rungs_claiming_one_place_are_refused_by_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.syspath_prepend(str(tmp_path))
    _plant(tmp_path, "first", 3)
    _plant(tmp_path, "second", 3)
    with pytest.raises(
        ValueError, match=r"judge_rung_first and judge_rung_second both claim place 3"
    ):
        judge_rung.find(tmp_path, "")


def test_changing_a_rungs_file_changes_the_name_the_answers_are_kept_under() -> None:
    found = judge_rung.find()
    parts = judge_rung.code_of(found)
    assert set(parts) == {"lab.judge_rung_costs", "lab.judge_rung_luck"}
    edited = {**parts, "lab.judge_rung_luck": "another digest"}
    assert judge_kept.name_of(parts) != judge_kept.name_of(edited)
