"""The chance rung of the new ladder: a market with no edge is refused by it alone."""

from __future__ import annotations

from pathlib import Path

from lab import judge, judge_rung_chance


def test_a_market_with_no_edge_is_refused_by_the_chance_rung_alone_and_the_judge_names_it_nowhere(  # noqa: E501 the card names it
) -> None:
    """The chance rung owns only the planted market with no edge, refuses it on at least 9 seeds
    of 10, is among the door's placed rungs, the door's own check finds every frozen answer right,
    and the judge's own file names that market nowhere, nor a strategy kind of its name."""
    placed = judge_rung_chance.placed()
    rung = placed.rung
    assert rung.name == "chance"
    assert placed.owns == {"none": "chance"}
    assert [w for w, n in judge.OWNER.items() if n == "chance"] == ["none"]
    assert "chance" in [p.rung.name for p in judge.PLACED]
    none = judge_rung_chance.CHANCED["none"]
    assert judge.PLANTED["none"] is none
    refused = sum(not rung.judge(judge.market(s, none), dict(rung.marks)) for s in range(10))
    assert refused >= 9, refused
    assert judge.faults(rung, judge.DOOR_COLUMNS.get("chance")) == []
    assert '"none"' not in Path(judge.__file__).read_text()
    assert "none" not in judge.SHORT_KINDS
