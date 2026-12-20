"""The alive rung: a market holding a line that stopped for good is refused, by it alone."""

from lab import judge
from lab.worlds import Plant


def test_a_market_with_a_line_that_stopped_for_good_is_refused_by_the_alive_rung_alone() -> None:
    """The alive rung refuses a dead line on five seeds of five, passes the rest, answers held."""
    named = {r.name: r for r in judge.WRITTEN}
    assert "alive" in named, f"no alive rung is written: {sorted(named)}"
    rung = named["alive"]
    marks = dict(rung.marks)
    for seed in range(5):
        assert not rung.judge(judge.market(seed, Plant(None, fault="died")), marks), seed
        for plant in (Plant(1.0), Plant(None), Plant(None, fault="fall")):
            assert rung.judge(judge.market(seed, plant), marks), (seed, plant)
    assert judge.OWNER["died"] == "alive"
    assert judge.faults(rung, judge.DOOR_COLUMNS["alive"]) == []
