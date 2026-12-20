"""The judge's slow proofs use the machine's cores, each market still judged."""

from __future__ import annotations

import os

import pytest
import test_lab_judge

from lab import judge_book, judge_rung_survival


def test_the_slowest_sizing_case_is_judged_across_cores_never_one_market_at_a_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The sizing case holds its verdict while its own process sizes at most 40 markets."""
    real, here = judge_rung_survival.named, os.getpid()
    sized: list[int] = []

    def counted(
        book: judge_book.Book, seed: int, limit: float = judge_rung_survival.FALL_LIMIT
    ) -> judge_rung_survival.Named:
        if os.getpid() == here:
            sized.append(1)
            assert len(sized) <= 40, "the sizing case sizes its markets one by one in one process"
        return real(book, seed, limit)

    monkeypatch.setattr(judge_rung_survival, "named", counted)
    test_lab_judge.test_the_size_named_keeps_the_fall_inside_the_limit_ten_years_on()
