"""A rung's proof is kept by the hash of its code and read by every process, never re-proven."""

from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from lab import judge, judge_board, judge_inputs, judge_rung_command, worlds
from lab.judge_kept import Store


def test_a_rungs_proof_is_kept_by_the_hash_of_its_code_and_a_new_process_reads_it_never_proving_again(  # noqa: E501 - the card names this check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    proved: list[str] = []

    def stands(rung: judge.Rung) -> bool:
        proved.append(rung.name)
        return True

    monkeypatch.setattr(judge_board, "PROOFS", tmp_path)
    monkeypatch.setattr(judge_board, "_stands", stands)
    every = sorted(r.name for r in judge_board.BOARD_RUNGS)
    try:
        judge_board._up.cache_clear()
        first = judge_board._up()
        judge_board._up.cache_clear()  #: a new process: nothing held in memory
        second = judge_board._up()
        assert [r.name for r in first] == [r.name for r in second]
        assert sorted(proved) == every, "a second process proved the rungs again"
        monkeypatch.setattr(judge_board, "_code_digest", lambda name: f"changed {name}")
        judge_board._up.cache_clear()
        judge_board._up()
        judge_board._up.cache_clear()
        judge_board._up()
        assert sorted(proved) == sorted(every * 2), "changed code was not proved again once"
    finally:
        judge_board._up.cache_clear()


@pytest.mark.parametrize("changed", [judge_rung_command, worlds, judge_inputs])
def test_a_change_to_the_command_file_every_proof_runs_makes_each_rungs_proof_again(  # noqa: E501 - the card names this check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, changed: ModuleType
) -> None:
    made: list[str] = []

    def stands(rung: judge.Rung) -> bool:
        made.append(rung.name)
        return True

    monkeypatch.setattr(judge_board, "_stands", stands)
    every = sorted(r.name for r in judge_board.BOARD_RUNGS)
    store = Store(tmp_path)
    judge_board._proved(store)
    judge_board._proved(store)
    assert sorted(made) == every, "an unchanged tree did not read every proof back"
    real = Path.read_text
    command = Path(str(changed.__file__)).resolve()

    def planted(self: Path, *args: Any, **kwargs: Any) -> str:
        text = real(self, *args, **kwargs)
        return text + "\n# a planted change\n" if self.resolve() == command else text

    monkeypatch.setattr(Path, "read_text", planted)
    made.clear()
    judge_board._proved(store)
    assert sorted(made) == every, f"an old proof was read back after {changed.__name__} changed"
