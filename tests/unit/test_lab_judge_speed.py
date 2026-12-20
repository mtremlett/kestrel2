"""The judge's slowest proofs spread across the machine's cores, every market still judged."""

from __future__ import annotations

import os

import pytest
import test_lab_judge as case

from lab import judge_book, judge_rung_survival

MOST_IN_ONE_PROCESS = 40


def test_the_slowest_sizing_case_is_judged_across_cores_never_one_market_at_a_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The sizing case sizes its 200 thirty-year markets with its verdict intact, and the test's
    own process sizes no more than 40 of them: the rest are sized by other processes."""
    here = os.getpid()
    real = judge_rung_survival.named
    mine: list[int] = []

    def counted(
        book: judge_book.Book, seed: int, limit: float = judge_rung_survival.FALL_LIMIT
    ) -> judge_rung_survival.Named:
        if os.getpid() == here:
            mine.append(seed)
            assert (
                len(mine) <= MOST_IN_ONE_PROCESS
            ), f"{len(mine)} markets sized one after another in the test's own process"
        return real(book, seed, limit)

    monkeypatch.setattr(judge_rung_survival, "named", counted)
    case.test_the_size_named_keeps_the_fall_inside_the_limit_ten_years_on()
