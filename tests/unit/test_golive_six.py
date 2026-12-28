"""Going live is asked of the A-GATE's six criteria, never of the three it once had."""

from __future__ import annotations

from desk import golive
from desk.golive import Count


def test_an_a_gate_of_fewer_than_six_criteria_is_never_whole() -> None:
    """NORTH_STAR G2 has six criteria: three met of an old three is three of six, and short."""
    faults: dict[str, list[str]] = {kind: [] for kind in golive.FAULT_KINDS}
    needs = dict.fromkeys(golive.STILL_NEEDS, True)

    def asked(have: int | None, needed: int) -> golive.Answer:
        return golive.answer(Count(have, needed), Count(10, 10), faults, needs)

    assert asked(3, 3).short == ("A-GATE: 3 of 6",)
    assert asked(5, 5).short == ("A-GATE: 5 of 6",)
    assert asked(None, 6).short == ("A-GATE: no record",)
    assert asked(6, 6).may_be_considered
