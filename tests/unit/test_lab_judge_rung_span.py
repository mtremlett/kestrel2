"""The span rung of the new ladder (root-blocker row 279)."""

from __future__ import annotations

import importlib

from lab import judge

SPAN_OWNS = ("short", "late", "holed")


def test_a_market_every_line_of_which_lacks_its_last_first_or_a_middle_session_is_refused_by_the_span_rung_alone(  # noqa: E501 - the check is named by the card
) -> None:
    """The span rung owns exactly the short, late and holed markets, refuses each on five seeds of
    five, passes a true edge on five of five, is placed, and its answers are right."""
    span = importlib.import_module("lab.judge_rung_span")
    got = span.placed()
    assert got.owns == dict.fromkeys(SPAN_OWNS, "span")
    marks = dict(got.rung.marks)
    for world in SPAN_OWNS:
        said = [got.rung.judge(judge.market(s, judge.PLANTED[world]), marks) for s in range(5)]
        assert not any(said), world
    edge = [got.rung.judge(judge.market(s, judge.PLANTED["edge-1.0"]), marks) for s in range(5)]
    assert all(edge)
    assert got.rung.name in {p.rung.name for p in judge.PLACED}
    assert judge.faults(got.rung, (got.rung.marks, got.answers)) == []
