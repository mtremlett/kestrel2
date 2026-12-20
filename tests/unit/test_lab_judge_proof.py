"""A rung's proof is kept by the hash of its code and read by every process, never re-proven."""

from pathlib import Path

import pytest

from lab import judge, judge_board


def test_a_rungs_proof_is_kept_by_the_hash_of_its_code_and_a_new_process_reads_it_never_proving_again(  # noqa: E501 - the card names this check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    proved: list[str] = []

    def stands(rung: judge.Rung) -> bool:
        proved.append(rung.name)
        return True

    monkeypatch.setattr(judge_board, "PROOFS", tmp_path, raising=False)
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
