"""The stress rung of the new ladder: a line held through a true 70% fall refuses the strategy."""

import numpy as np

from lab import judge, judge_rung, judge_rung_stress
from lab.worlds import YEAR


def test_a_market_where_one_line_truly_falls_seventy_per_cent_is_refused_by_the_stress_rung_alone() -> (  # noqa: E501 - the card names this check
    None
):
    """The stress rung, in its own file and place, owns only the planted market where one line
    falls 70% in five calm sessions; the door's own check finds its frozen answers right, and it
    refuses that market on every seed tried; one holding it a day late passes."""
    stress = {p.rung.name: p for p in judge_rung.discover()}["stress"]
    assert stress.owns == {"fall": "stress"}
    assert judge.DOOR_COLUMNS["stress"][1]["fall"].passes is False
    assert judge.faults(stress.rung, judge.DOOR_COLUMNS["stress"]) == []
    marks = dict(stress.rung.marks)
    fall = judge.PLANTED["fall"]
    assert not any(stress.rung.judge(judge.market(s, fall), marks) for s in range(5))
    prices, held = judge.market(0, fall).prices, np.zeros((10, 20 * YEAR), dtype=bool)
    held[4, 6 * YEAR - 1 : 6 * YEAR + 4] = True  #: line 4 held at the closes before its five falls
    assert not judge_rung_stress.stands(prices, held, marks)
    assert judge_rung_stress.stands(prices, np.roll(held, 1, axis=1), marks)  #: a day late: 62%
