"""The alive rung of the new ladder: a market holding a line that stopped for good is refused."""

from lab import judge, judge_rung

OTHERS = ("edge-1.0", "none", "fall")


def test_a_market_with_a_line_that_stopped_for_good_is_refused_by_the_alive_rung_alone() -> None:
    """The alive rung, in its own file and place, owns only the planted market with a died line;
    the door's own check finds its frozen answers right, it refuses that market on every seed
    tried, and passes markets with an edge, with none and with a true fall."""
    alive = {p.rung.name: p for p in judge_rung.discover()}.get("alive")
    assert alive is not None, "no alive rung is placed, so the died market has no rung to refuse it"
    assert alive.owns == {"died": "alive"}
    column = judge.DOOR_COLUMNS["alive"][1]
    assert column["died"].passes is False
    assert all(column[k].passes for k in OTHERS)
    assert judge.faults(alive.rung, judge.DOOR_COLUMNS["alive"]) == []
    marks = dict(alive.rung.marks)
    died = judge.PLANTED["died"]
    assert not any(alive.rung.judge(judge.market(s, died), marks) for s in range(5))
    for kind in OTHERS:
        plant = judge.PLANTED[kind]
        assert all(alive.rung.judge(judge.market(s, plant), marks) for s in range(5)), kind
