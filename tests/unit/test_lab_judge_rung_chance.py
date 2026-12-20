"""The chance rung of the new ladder: a market with no edge is refused by it alone."""

from __future__ import annotations

from lab import judge, judge_rung_chance


def test_a_market_with_no_edge_is_refused_by_the_chance_rung_alone_on_nine_seeds_of_ten() -> None:
    """The chance rung owns only the planted market with no edge, refuses it on at least 9 seeds
    of 10, is among the door's placed rungs, and the door's own check finds every frozen answer
    it gives right on every planted market it is asked."""
    placed = judge_rung_chance.placed()
    rung = placed.rung
    assert rung.name == "chance"
    assert placed.owns == {"none": "chance"}
    assert [w for w, n in judge.OWNER.items() if n == "chance"] == ["none"]
    assert "chance" in [p.rung.name for p in judge.PLACED]
    none = judge.PLANTED["none"]
    refused = sum(not rung.judge(judge.market(s, none), dict(rung.marks)) for s in range(10))
    assert refused >= 9, refused
    assert judge.faults(rung, judge.DOOR_COLUMNS.get("chance")) == []
