"""judge_counted's naming of the ladder's proofs: each source file parsed once a start."""

import ast
import hashlib
from collections import Counter
from collections.abc import Callable
from pathlib import Path

import pytest

from lab import judge_board as jb
from lab import judge_counted


def test_naming_every_rungs_proof_parses_each_source_file_of_the_ladder_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every rung of the board asked twice for the files its proof is made by, as one start of
    the board asks: no source file is parsed more than once in the process, each answer is the
    same both times and still holds the rung's own file and the planted markets' makers, and a
    file the caller declines is neither given nor followed."""
    parsed: Counter[str] = Counter()
    real: Callable[..., ast.Module] = ast.parse

    def counting(source: object, *more: object, **how: object) -> ast.Module:
        parsed[hashlib.sha256(str(source).encode()).hexdigest()] += 1
        return real(source, *more, **how)

    monkeypatch.setattr(ast, "parse", counting)
    first: dict[str, list[Path]] = {}
    for _ in range(2):
        for rung in jb.BOARD_RUNGS:
            own = rung.judge.__module__
            got = judge_counted.sources((own, "lab.worlds", "lab.judge_inputs"))
            assert {p.stem for p in got} >= {own.split(".")[1], "worlds", "judge_inputs"}
            assert first.setdefault(rung.name, got) == got
    alone = judge_counted.sources(("lab.judge_final",), lambda stem: stem == "judge_final")
    assert [p.stem for p in alone] == ["judge_final"]
    most = max(parsed.values(), default=0)
    assert most <= 1, f"one source file was parsed {most} times in one start"
